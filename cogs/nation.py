import discord
from discord.app_commands import guild_only
from discord.ext import commands
import bot_package.custom_func as Cf
from bot_package.data import flamcoin_symbol, automatic_message
from urllib.parse import urlparse
from datetime import datetime, UTC

def is_valid_url(url: str) -> bool:
    if len(url) > 2048 or any(c.isspace() for c in url):
        return False
    try:
        parsed = urlparse(url)
    except ValueError:
        return False
    return parsed.scheme in ("http", "https") and "." in parsed.netloc

role_trad = {
    "leader": "Leader",
    "admin": "Administrateur",
    "mod": "Modérateur",
    "manager": "Manager",
    "member": "Membre",
    "limited": "Membre Limité"
}

role_description = {
    "leader": "Le chef de la nation",
    "admin": "Pouvoir absolu sur tout, sauf le leader et les autres administrateur, et dissoudre la nation",
    "mod": "Permet de gérer les membres, mais pas l'automation",
    "manager": "Permet de gérer l'automation, mais pas les membres",
    "member": "Ne permet de gérer ni les membres ni l'automation",
    "limited": "Ne peut pas déposer ou retirer de l'argent ou des objets"
}

state_trad = {
    "working": "🕒 En cours de travail",
    "inactive": "❌ Incatif",
    "ready": "✅ Prêt"
}

def get_recipe_str(recipe_id, shop, craft):
    if recipe_id is None:
        return "*Aucune recette | 0s*"
    recipe = craft[recipe_id]
    input_str = ""
    for item_id, amount in recipe["input"].items():
        item = shop[item_id]
        input_str += f"**{item["emoji"]} {item["name"]} x {amount}** + "
    input_str = input_str.removesuffix(" + ")

    output_str = ""
    for item_id, amount in recipe["output"].items():
        item = shop[item_id]
        output_str += f"**{item["emoji"]} {item["name"]} x {amount}** + "
    output_str = output_str.removesuffix(" + ")

    return f"**{input_str}** -> **{output_str}** | {recipe["duration"]}"

class ItemSelect(discord.ui.Select):
    def __init__(self, items, page=0, callback_func=None):
        self.items = items
        self.page = page
        self.callback_func = callback_func

        start = page * 25
        page_items = items[start:start + 25]

        options = [
            discord.SelectOption(
                label=item["name"][:100],
                value=str(item_id),
                description=item["description"][:100] or None,
                emoji=item["emoji"] or None
            )
            for item_id, item in page_items
        ]
        super().__init__(
            placeholder="Choisis un objet...",
            options=options
        )

    async def callback(self, interaction: discord.Interaction):
        if self.callback_func:
            await self.callback_func(interaction, self.values[0])

class ItemSelectionWarehouse(discord.ui.View):
    def __init__(self, ctx, nation_id, nation, callback_func):
        super().__init__()
        self.ctx = ctx
        self.nation_id = nation_id
        self.nation = nation
        self.callback_func = callback_func
        self.user_data = Cf.get_user_data(self.ctx.author.id, self.ctx.guild.id)
        for member in self.nation["members"]:
            if member["id"] == self.ctx.author.id:
                self.role = member["role"]
                break
        self.page = 0
        self.max_pages = max(1, (len(self.nation["items"]) + 24) //25)
        self.items = {}
        shop = Cf.get_shop(self.ctx.guild.id)
        for item_id, amount in self.nation["items"].items():
            item = shop[item_id]
            if item["sellable"]:
                self.items[item_id] = amount
        shop = Cf.get_shop(self.ctx.guild.id)
        self.withdraw_select = ItemSelect([(item_id, item) for item_id, item in shop.items() if item_id in self.items], self.page, self.callback_func)
        self.add_item(self.withdraw_select)

        self.update_buttons()

    async def update(self, interaction):
        self.update_buttons()
        self.update_select()
        await interaction.response.edit_message(view=self, embed=self.create_embed())

    def update_select(self):
        self.remove_item(self.withdraw_select)
        shop = Cf.get_shop(self.ctx.guild.id)
        self.withdraw_select = ItemSelect([(item_id, item) for item_id, item in shop.items() if item_id in self.items], self.page, self.callback_func)
        self.add_item(self.withdraw_select)

    def update_buttons(self):
        self.previous.disabled = self.page == 0
        self.next.disabled = self.page == self.max_pages - 1 or self.max_pages == 0

    def create_embed(self):
        start = self.page*25
        end = start+25
        items_str = ""
        shop = Cf.get_shop(self.ctx.guild.id)
        for item_id, amount in list(self.items.items())[start:end]:
            item = shop[item_id]
            items_str += f"- **{item["emoji"]} {item["name"]}** : {amount}\n> {item["description"]}\n> {item["sell_price"]}{flamcoin_symbol}\n"
        embed = discord.Embed(color=self.nation["color"], title=f"Entrepôt de {self.nation["name"]}", description="Choisissez un objet à vendre\n"+items_str)
        embed.set_footer(text=f"Page {self.page+1}/{self.max_pages} • {len(self.nation["items"])} objets différents")
        return embed

    @discord.ui.button(label="Précédent", style=discord.ButtonStyle.secondary)
    async def previous(self, interaction, button):
        self.page -= 1
        await self.update(interaction)

    @discord.ui.button(label="Suivant", style=discord.ButtonStyle.secondary)
    async def next(self, interaction, button):
        self.page += 1
        await self.update(interaction)

class RoleSelect(discord.ui.Select):
    def __init__(self, allowed_roles, callback_func):
        self.callback_func = callback_func
        options = [discord.SelectOption(label=role_trad[role], value=role, description=role_description[role]) for role in allowed_roles]
        super().__init__(options=options)

    async def callback(self, interaction):
        await self.callback_func(interaction, self.values[0])

class RoleView(discord.ui.View):
    def __init__(self, allowed_roles, callback_func):
        super().__init__()
        select = RoleSelect(allowed_roles, callback_func)
        self.add_item(select)

class MemberSelect(discord.ui.Select):
    def __init__(self, members, callback_func):
        options = [discord.SelectOption(label=Cf.get_username(user_id) if Cf.get_username(user_id) else str(user_id), value=user_id) for user_id in members]
        self.callback_func = callback_func
        super().__init__(options=options, placeholder="Choisissez un membre...")

    async def callback(self, interaction: discord.Interaction):
        await self.callback_func(interaction, self.values[0])

class CraftSelect(discord.ui.Select):
    def __init__(self, craft, shop, page, callback_func, placeholder):
        self.callback_func=callback_func
        options = []
        start = page*25
        end = start+25
        for recipe_id, recipe in list(craft.items())[start:end]:
            output_str = ""
            for item_id, amount in recipe["output"].items():
                output_str += f"{shop[item_id]["emoji"]} {shop[item_id]["name"]} x {amount} + "
            output_str = output_str.removesuffix(" + ")
            options.append(discord.SelectOption(label=f"Recette -> {output_str}"[:100], value=recipe_id))
        super().__init__(options=options, placeholder=placeholder)

    async def callback(self, interaction: discord.Interaction):
        await self.callback_func(interaction, self.values[0])

class CraftSelection(discord.ui.View):
    def __init__(self, craft, shop, callback_func):
        super().__init__()
        self.page = 0
        self.max_pages = max(1, (len(craft) + 24) // 25)
        self.craft = craft
        self.shop = shop
        self.callback_func = callback_func
        self.select = CraftSelect(self.craft, self.shop, self.page, self.callback_func, "Choisis une recette...")
        self.add_item(self.select)

    async def update(self, interaction):
        self.update_select()
        await interaction.response.edit_message(embed=self.create_embed(), view=self)

    def update_select(self):
        self.remove_item(self.select)
        self.select = CraftSelect(self.craft, self.shop, self.page, self.callback_func, "Choisis une recette...")
        self.add_item(self.select)

    def create_embed(self):
        embed = discord.Embed(
            color=discord.Color.blue(),
            description="Choisis une recette à automatiser\n"
        )
        start = self.page * 25
        end = start + 25
        for recipe_id, recipe in list(self.craft.items())[start:end]:
            recipe_str = get_recipe_str(recipe_id, self.shop, self.craft)
            embed.description += "- " + recipe_str + "\n"
        embed.set_footer(text=f"Page {self.page + 1}/{self.max_pages}")
        return embed

    @discord.ui.button(label="Précédent", style=discord.ButtonStyle.secondary)
    async def previous(self, interaction, button):
        self.page -= 1
        await self.update(interaction)

    @discord.ui.button(label="Suivant", style=discord.ButtonStyle.secondary)
    async def next(self, interaction, button):
        self.page += 1
        await self.update(interaction)

class PlaceSelect(discord.ui.Select):
    def __init__(self, places, callback_func):
        self.callback_func = callback_func
        options = [discord.SelectOption(label=place["name"], value=place_id) for place_id, place in places]
        super().__init__(options=options)

    async def callback(self, interaction):
        await self.callback_func(interaction, self.values[0])

class PlaceSelection(discord.ui.View):
    def __init__(self, places, callback_func):
        super().__init__()
        select = PlaceSelect(places, callback_func)
        self.add_item(select)

class StringModal(discord.ui.Modal):
    def __init__(self, title, label, placeholder, callback_func):
        super().__init__(title=title)
        self.callback_func = callback_func
        self.string = discord.ui.TextInput(placeholder=placeholder)
        self.add_item(discord.ui.Label(
            text=label,
            component=self.string
        ))

    async def on_submit(self, interaction):
        await self.callback_func(interaction, self.string.value)

class DepositItemView(discord.ui.View):
    def __init__(self, items, callback_func=None):
        super().__init__(timeout=180)
        self.items = items
        self.page = 0
        self.max_pages = max(1, (len(items) + 24) // 25)
        self.callback_func = callback_func

        self.select = ItemSelect(items, self.page, self.callback_func)
        self.add_item(self.select)

        self.update_buttons()

    def update_buttons(self):
        self.previous.disabled = self.page == 0
        self.next.disabled = self.page >= self.max_pages - 1

    async def change_page(self, interaction, page):
        self.page = page

        self.remove_item(self.select)
        self.select = ItemSelect(self.items, self.page, self.callback_func)
        self.add_item(self.select)

        self.update_buttons()

        await interaction.response.edit_message(view=self)

    @discord.ui.button(label="Précédent", style=discord.ButtonStyle.secondary)
    async def previous(self, interaction, button):
        await self.change_page(interaction, self.page - 1)

    @discord.ui.button(label="Suivant", style=discord.ButtonStyle.secondary)
    async def next(self, interaction, button):
        await self.change_page(interaction, self.page + 1)

def get_role(nation, user_id):
    if nation:
        for member in nation["members"]:
            if member["id"] == user_id:
                return member["role"]
    return None

class ProfileSelection(discord.ui.View):
    def __init__(self, guild_id, callback_func):
        super().__init__()
        self.callback_func = callback_func

        profiles = Cf.get_profiles(guild_id)
        self.select = discord.ui.Select(
            options=[
                discord.SelectOption(label=profile, value=profile) for profile in profiles
            ],
            placeholder="Choisissez un profil"
        )
        self.select.callback = self.callback
        self.add_item(self.select)

    async def callback(self, interaction):
        await self.callback_func(interaction, self.select.values[0])

class InviteAnswer(discord.ui.View):
    def __init__(self, nation_id, inviter_id, target_id):
        super().__init__(timeout=300)
        self.nation_id = nation_id
        self.inviter_id = inviter_id
        self.target_id = target_id

    async def interaction_check(self, interaction):
        if interaction.user.id != self.target_id:
            await interaction.response.send_message("Cette invitation n'est pas pour toi", ephemeral=True)
            return False
        return True

    async def close(self, interaction, text):
        self.stop()
        await interaction.response.edit_message(content=text, embed=None, view=None)

    @discord.ui.button(label="Accepter", style=discord.ButtonStyle.green)
    async def accept(self, interaction, button):
        # on recharge tout : la situation a pu changer depuis l'invitation
        nation = Cf.get_nation(self.nation_id, interaction.guild.id)
        if get_role(nation, self.inviter_id) not in ["leader", "admin", "mod", "manager", "member"]:
            await self.close(interaction, "Cette invitation n'est plus valide.")
            return
        user_data = Cf.get_user_data(self.target_id, interaction.guild.id)
        if user_data["nation"]:
            await interaction.response.send_message("Tu es déjà dans une nation", ephemeral=True)
            return
        nation["members"].append({"id": self.target_id, "role": "member"})
        user_data["nation"] = self.nation_id
        Cf.set_nation(self.nation_id, interaction.guild.id, nation)
        Cf.set_user_data(self.target_id, interaction.guild.id, user_data)
        await self.close(interaction, f"<@{self.target_id}> a rejoint la nation !")

    @discord.ui.button(label="Refuser", style=discord.ButtonStyle.red)
    async def decline(self, interaction, button):
        await self.close(interaction, f"<@{self.target_id}> a refusé l'invitation.")

class InviteView(discord.ui.View):
    def __init__(self, bot, nation_id, callback_func):
        super().__init__()
        self.bot = bot
        self.nation_id = nation_id
        self.callback_func = callback_func

    @discord.ui.select(cls=discord.ui.UserSelect, placeholder="Choisissez un membre à inviter...")
    async def select_user(self, interaction, select):
        target = select.values[0]
        guild_id = interaction.guild.id
        nation = Cf.get_nation(self.nation_id, guild_id)
        if get_role(nation, interaction.user.id) not in ["leader", "admin", "mod", "manager", "member"]:
            error = "Vous n'avez plus la permission d'inviter"
        elif not isinstance(target, discord.Member):
            error = "Vous ne pouvez pas inviter cet utilisateur"
        elif Cf.get_user_data(target.id, guild_id)["nation"]:
            error = "Ce membre est déjà dans une nation"
        else:
            error = None
        if error:
            await interaction.response.send_message(error, ephemeral=True)
            return

        if target == self.bot.user:
            user_data = Cf.get_user_data(target.id, guild_id)
            await interaction.response.defer()
            answer = None
            for i in range(5):
                try:
                    answer = Cf.ask(f"{interaction.user.display_name} t'invite à rejoindre **{nation['name']}**. Veux-tu rejoindre la nation ? Répond avec \"oui\" ou \"non\" UNIQUEMENT. Tu ne peux pas utiliser de commandes pour ce message précis.", Cf.get_ai_config(interaction.guild, "BelloBot"), Cf.get_messages(self.bot, interaction.guild_id))
                except Cf.errors.ServerError:
                    continue
            if not answer:
                await interaction.followup.send("BelloBot n'a pas pu répondre", ephemeral=True)
                return
            if "oui" in answer:
                await interaction.followup.send("BelloBot a accepté l'invitation", ephemeral=True)
                user_data["nation"] = self.nation_id
                nation["members"].append({"id": target.id, "role": "member"})
                Cf.set_nation(self.nation_id, guild_id, nation)
                Cf.set_user_data(target.id, guild_id, user_data)
                Cf.add_message(
                    guild_id,
                    0,
                    f"{interaction.user.display_name} a invité BelloBot à rejoindre {nation['name']}. Il a accepté.",
                    interaction.channel.name,
                    datetime.now(UTC).isoformat()
                )
            else:
                await interaction.followup.send("BelloBot a refusé l'invitation", ephemeral=True)
                Cf.add_message(
                    guild_id,
                    0,
                    f"{interaction.user.display_name} a invité BelloBot à rejoindre {nation['name']}. Il a accepté.",
                    interaction.channel.name,
                    datetime.now(UTC).isoformat()
                )
            return

        embed = discord.Embed(color=nation["color"], title="Invitation dans une nation", description=f"{interaction.user.mention} t'invite à rejoindre **{nation['name']}**")
        view = InviteAnswer(self.nation_id, interaction.user.id, target.id)
        await interaction.response.send_message(target.mention, embed=embed, view=view)

    async def invite_profile_callback(self, interaction, profile):
        guild_id = interaction.guild_id

        profiles = Cf.get_profiles(guild_id)
        main_webhook_id = profiles[profile]["main_webhook_id"]

        user_data = Cf.get_user_data(main_webhook_id, guild_id)
        if user_data["nation"]:
            await interaction.response.send_message(f"{profile} est déjà dans une nation", ephemeral=True)
            return
        nation = Cf.get_nation(self.nation_id, guild_id)
        await interaction.response.defer()
        answer = None
        for i in range(5):
            try:
                answer = Cf.ask(
                    f"{interaction.user.display_name} t'invite à rejoindre {nation['name']}. Veux-tu rejoindre la nation ? Répond avec \"oui\" ou \"non\" UNIQUEMENT. Tu ne peux pas utiliser de commandes pour ce message précis.",
                    Cf.get_ai_config(interaction.guild, profile), Cf.get_messages(self.bot, interaction.guild_id))
            except Cf.errors.ServerError:
                continue
        if not answer:
            await interaction.followup.send(f"{profile} n'a pas pu répondre", ephemeral=True)
            return
        if "oui" in answer:
            await interaction.followup.send(f"{profile} a accepté l'invitation", ephemeral=True)
            user_data["nation"] = self.nation_id
            nation["members"].append({"id": main_webhook_id, "role": "member"})
            Cf.set_nation(self.nation_id, guild_id, nation)
            Cf.set_user_data(main_webhook_id, guild_id, user_data)
            Cf.add_message(
                guild_id,
                0,
                f"{interaction.user.display_name} a invité {profile} à rejoindre {nation['name']}. Il a accepté.",
                interaction.channel.name,
                datetime.now(UTC).isoformat()
            )
        else:
            await interaction.followup.send(f"{profile} a refusé l'invitation", ephemeral=True)
            Cf.add_message(
                guild_id,
                0,
                f"{interaction.user.display_name} a invité {profile} à rejoindre {nation['name']}. Il a refusé.",
                interaction.channel.name,
                datetime.now(UTC).isoformat()
            )

    @discord.ui.button(label="Inviter un profil", style=discord.ButtonStyle.green)
    async def invite_profile(self, interaction, button):
        profiles = Cf.get_profiles(interaction.guild.id)
        if not profiles:
            await interaction.response.send_message("Il n'y a pas de profil sur ce serveur", ephemeral=True)
            return
        view = ProfileSelection(interaction.guild.id, self.invite_profile_callback)
        embed = discord.Embed(color=discord.Color.blue(), description="Choisissez un profil à inviter")
        await interaction.response.edit_message(view=view, embed=embed)

    @discord.ui.button(label="Retour", style=discord.ButtonStyle.secondary)
    async def back(self, interaction, button):
        await self.callback_func(interaction)

class NationMember(discord.ui.View):
    def __init__(self, ctx, nation_id, nation, user_id, callback_func):
        super().__init__()
        self.ctx = ctx
        self.nation_id = nation_id
        self.nation = nation
        self.user_id = int(user_id)
        self.callback_func = callback_func

        for member in self.nation["members"]:
            if member["id"] == self.ctx.author.id:
                self.role = member["role"]
            if member["id"] == self.user_id:
                member_role = member["role"]
        self.change_role_button.disabled = member_role == "leader" or (member_role == "admin" and self.role != "leader") or (member_role == "mod" and self.role not in ["leader", "admin"]) or self.role in ["member", "limited", "manager"]
        self.delegate_nation_button.disabled = not (self.role == "leader" and member_role != "leader")
        self.kick_button.disabled = self.change_role_button.disabled

    def create_embed(self):
        for member in self.nation["members"]:
            if member["id"] == self.user_id:
                role = member["role"]
                break
        embed = discord.Embed(
            color=self.nation["color"],
            title=f"Gestion de {Cf.get_username(self.user_id)}",
            description=f"<@{self.user_id}> : **{role_trad[role]}**\n"
        )
        return embed

    async def change_role(self, interaction, new_role):
        for member in self.nation["members"]:
            if member["id"] == self.user_id:
                member["role"] = new_role
        Cf.set_nation(self.nation_id, self.ctx.guild.id, self.nation)
        await self.callback_func(interaction)

    @discord.ui.button(label="Changer le rôle", style=discord.ButtonStyle.blurple)
    async def change_role_button(self, interaction, button):
        allowed_roles = ["limited", "member", "manager"]
        if self.role in ["admin", "leader"]:
            allowed_roles.append("mod")
        if self.role == "leader":
            allowed_roles.append("admin")
        view = RoleView(allowed_roles, self.change_role)
        embed = discord.Embed(color=self.nation["color"], description=f"Choisissez un rôle pour <@{self.user_id}>")
        await interaction.response.edit_message(embed=embed, view=view)

    @discord.ui.button(label="Déléguer la nation", style=discord.ButtonStyle.green)
    async def delegate_nation_button(self, interaction, button):
        for i, member in enumerate(self.nation["members"]):
            if member["id"] == self.ctx.author.id:
                self_member = i
            if member["id"] == self.user_id:
                delegate_member = i
        self.nation["members"][self_member]["role"] = "member"
        self.nation["members"][delegate_member]["role"] = "leader"
        Cf.set_nation(self.nation_id, self.ctx.guild.id, self.nation)
        await self.callback_func(interaction)

    @discord.ui.button(label="Expulser", style=discord.ButtonStyle.red)
    async def kick_button(self, interaction, button):
        for member in self.nation["members"]:
            if member["id"] == self.user_id:
                kick_member = member
                break
        self.nation["members"].remove(kick_member)
        user_data = Cf.get_user_data(self.user_id, self.ctx.guild.id)
        user_data["nation"] = None
        Cf.set_user_data(self.user_id, self.ctx.guild.id, user_data)
        Cf.set_nation(self.nation_id, self.ctx.guild.id, self.nation)
        await self.callback_func(interaction)

    @discord.ui.button(label="Retour", style=discord.ButtonStyle.secondary)
    async def back(self, interaction, button):
        await self.callback_func(interaction)

class NationMembers(discord.ui.View):
    def __init__(self, ctx, nation_id, nation, callback_func):
        super().__init__()
        self.ctx = ctx
        self.nation_id = nation_id
        self.nation = nation
        self.callback_func = callback_func
        for member in self.nation["members"]:
            if member["id"] == self.ctx.author.id:
                self.role = member["role"]
                break
        self.page = 0
        self.max_pages = max(1, (len(self.nation["members"]) + 24) // 25)

        self.update_buttons()

        start = self.page * 25
        end = start + 25
        self.select = MemberSelect([member["id"] for member in self.nation["members"][start:end]], self.select_member)
        self.add_item(self.select)

    async def update(self, interaction):
        self.update_buttons()
        self.update_nation()
        self.update_select()
        await interaction.response.edit_message(embed=self.create_embed(), view=self)

    def update_buttons(self):
        self.previous.disabled = self.page == 0
        self.next.disabled = self.page == self.max_pages - 1

    def update_nation(self):
        self.nation = Cf.get_nation(self.nation_id, self.ctx.guild.id)

    def update_select(self):
        self.remove_item(self.select)
        start = self.page * 25
        end = start + 25
        self.select = MemberSelect([member["id"] for member in self.nation["members"][start:end]], self.select_member)
        self.add_item(self.select)

    def create_embed(self):
        embed = discord.Embed(color=self.nation["color"], title=f"Membres de {self.nation["name"]}", description="")
        start = self.page*25
        end = start+25
        for member in self.nation["members"][start:end]:
            embed.description += f"- <@{member["id"]}> : **{role_trad[member['role']]}**\n"
        embed.set_footer(text=f"Page {self.page+1}/{self.max_pages} • {len(self.nation["members"])} membres")
        return embed

    async def select_member(self, interaction, user_id):
        view = NationMember(self.ctx, self.nation_id, self.nation, user_id, self.update)
        embed = view.create_embed()
        await interaction.response.edit_message(embed=embed, view=view)

    @discord.ui.button(label="Précédent", style=discord.ButtonStyle.secondary)
    async def previous(self, interaction, button):
        self.page -= 1
        await self.update(interaction)

    @discord.ui.button(label="Suivant", style=discord.ButtonStyle.secondary)
    async def next(self, interaction, button):
        self.page += 1
        await self.update(interaction)

    @discord.ui.button(label="Retour", style=discord.ButtonStyle.secondary)
    async def back(self, interaction, button):
        await self.callback_func(interaction)

class NationBank(discord.ui.View):
    def __init__(self, ctx, nation_id, nation, callback_func):
        super().__init__()
        self.ctx = ctx
        self.nation_id = nation_id
        self.nation = nation
        self.callback_func = callback_func
        self.user_data = Cf.get_user_data(self.ctx.author.id, self.ctx.guild.id)
        for member in self.nation["members"]:
            if member["id"] == self.ctx.author.id:
                self.role = member["role"]
                break
        self.update_buttons()

    def create_embed(self):
        embed = discord.Embed(
            color=self.nation["color"],
            title=f"Banque de {self.nation['name']}",
            description=f"""
**Argent stocké** : **{self.nation["money"]}{flamcoin_symbol}**
**Argent maximum** : **{self.nation["upgrades"]["bank"] * 2000 if self.nation["upgrades"]["bank"] != 5 else "Illimité"}**
"""
        )
        return embed

    async def update(self, interaction):
        self.update_nation()
        self.update_buttons()
        await interaction.response.edit_message(embed=self.create_embed(), view=self)

    def update_buttons(self):
        self.deposit_button.disabled = self.role == "limited"
        self.withdraw_button.disabled = self.role == "limited"

    def update_nation(self):
        self.nation = Cf.get_nation(self.nation_id, self.ctx.guild.id)
        for member in self.nation["members"]:
            if member["id"] == self.ctx.author.id:
                self.role = member["role"]
                break

    async def deposit(self, interaction, money):
        try:
            money = int(money)
        except ValueError:
            await interaction.response.send_message("Le montant n'est pas valide", ephemeral=True)
            return
        if money < 0:
            await interaction.response.send_message("Vous ne pouvez pas déposer de l'argent négatif", ephemeral=True)
            return
        self.user_data = Cf.get_user_data(self.ctx.author.id, self.ctx.guild.id)
        self.update_nation()
        if money > self.user_data["money"]:
            await interaction.response.send_message("Vous n'avez pas assez d'argent à déposer", ephemeral=True)
            return
        if money + self.nation["money"] > (self.nation["upgrades"]["bank"] * 2000 if self.nation["upgrades"]["bank"] != 5 else 999999999999):
            await interaction.response.send_message("La banque n'est pas assez développée pour contenir autant d'argent", ephemeral=True)
            return
        self.user_data["money"] -= money
        self.nation["money"] += money
        Cf.set_nation(self.nation_id, self.ctx.guild.id, self.nation)
        Cf.set_user_data(self.ctx.author.id, self.ctx.guild.id, self.user_data)
        await self.update(interaction)

    async def withdraw(self, interaction, money):
        try:
            money = int(money)
        except ValueError:
            await interaction.response.send_message("Le montant n'est pas valide", ephemeral=True)
            return
        if money < 0:
            await interaction.response.send_message("Vous ne pouvez pas déposer de l'argent négatif", ephemeral=True)
            return
        self.update_nation()
        if money > self.nation["money"]:
            await interaction.response.send_message("La nation n'a pas autant d'argent", ephemeral=True)
            return
        self.user_data["money"] += money
        self.nation["money"] -= money
        Cf.set_nation(self.nation_id, self.ctx.guild.id, self.nation)
        Cf.set_user_data(self.ctx.author.id, self.ctx.guild.id, self.user_data)
        await self.update(interaction)

    @discord.ui.button(label="Déposer de l'argent", style=discord.ButtonStyle.green)
    async def deposit_button(self, interaction, button):
        modal = StringModal("Déposer de l'argent", f"Argent à déposer (tu as {self.user_data["money"]}{flamcoin_symbol})", "300...", self.deposit)
        await interaction.response.send_modal(modal)

    @discord.ui.button(label="Récupérer de l'argent", style=discord.ButtonStyle.blurple)
    async def withdraw_button(self, interaction, button):
        modal = StringModal("Récupérer de l'argent",
                            f"Argent à récupérer (la nation en a {self.nation["money"]}{flamcoin_symbol})", "300...",
                            self.withdraw)
        await interaction.response.send_modal(modal)

    @discord.ui.button(label="Retour", style=discord.ButtonStyle.secondary)
    async def back_button(self, interaction, button):
        await self.callback_func(interaction)

class NationWarehouse(discord.ui.View):
    def __init__(self, ctx, nation_id, nation, callback_func):
        super().__init__()
        self.ctx = ctx
        self.nation_id = nation_id
        self.nation = nation
        self.callback_func = callback_func
        self.user_data = Cf.get_user_data(self.ctx.author.id, self.ctx.guild.id)
        for member in self.nation["members"]:
            if member["id"] == self.ctx.author.id:
                self.role = member["role"]
                break
        self.page = 0
        self.max_pages = max(1, (len(self.nation["items"]) + 24) //25)

        if len(self.nation["items"]) > 0:
            shop = Cf.get_shop(self.ctx.guild.id)
            self.withdraw_select = ItemSelect([(item_id, item) for item_id, item in shop.items() if item_id in self.nation["items"]], self.page, self.withdraw)
            self.add_item(self.withdraw_select)
        else:
            self.withdraw_select = None

        self.update_buttons()

    async def update(self, interaction):
        self.update_nation()
        self.update_buttons()
        self.update_select()
        await interaction.response.edit_message(view=self, embed=self.create_embed())

    def update_nation(self):
        self.nation = Cf.get_nation(self.nation_id, self.ctx.guild.id)

    def update_select(self):
        if len(self.nation["items"]) > 0:
            if self.withdraw_select:
                self.remove_item(self.withdraw_select)
            shop = Cf.get_shop(self.ctx.guild.id)
            self.withdraw_select = ItemSelect([(item_id, item) for item_id, item in shop.items() if item_id in self.nation["items"]], self.page, self.withdraw)
            self.add_item(self.withdraw_select)
        else:
            if self.withdraw_select:
                self.remove_item(self.withdraw_select)
            self.withdraw_select = None

    def update_buttons(self):
        self.previous.disabled = self.page == 0
        self.next.disabled = self.page == self.max_pages - 1 or self.max_pages == 0
        items = 0
        for item_id, amount in self.nation["items"].items():
            items += amount
        self.deposit_button.disabled = self.role == "limited" or (items == self.nation["upgrades"]["warehouse"]*30 if self.nation["upgrades"]["warehouse"] != 5 else False)
        if self.withdraw_select:
            self.withdraw_select.disabled = self.role == "limited" or not self.nation["items"]

    def create_embed(self):
        start = self.page*25
        end = start+25
        items_str = ""
        shop = Cf.get_shop(self.ctx.guild.id)
        for item_id, amount in list(self.nation["items"].items())[start:end]:
            item = shop[item_id]
            items_str += f"- **{item["emoji"]} {item["name"]}** : {amount}\n> {item["description"]}\n"
        embed = discord.Embed(color=self.nation["color"], title=f"Entrepôt de {self.nation["name"]}", description=items_str)
        embed.description += f"- Objets maximum : **{self.nation["upgrades"]["warehouse"] * 30 if self.nation["upgrades"]["warehouse"] != 5 else "Illimité"}**"
        embed.set_footer(text=f"Page {self.page+1}/{self.max_pages} • {len(self.nation["items"])} objets différents")
        return embed

    async def deposit(self, interaction, item_id):
        self.user_data = Cf.get_user_data(self.ctx.author.id, self.ctx.guild.id)
        if not item_id in self.user_data["items"]:
            await interaction.response.send_message("Vous n'avez plus cet objet. Tu te croyais malin à utiliser ou vendre cet objet avant de le mettre dans l'entrepôt ?", ephemeral=True)
        self.update_nation()
        items = 0
        for amount in self.nation["items"].values():
            items += amount
        if (items == self.nation["upgrades"]["warehouse"]*30) if self.nation["upgrades"]["warehouse"] != 5 else False:
            await interaction.response.send_message("L'entrepôt n'est pas capable de contenir autant d'objets. Tu te croyais malin à demander à quelqu'un d'autre de mettre un objet en même temps que toi ?", ephemeral=True)
            return

        if item_id in self.nation["items"]:
            self.nation["items"][item_id] += 1
        else:
            self.nation["items"][item_id] = 1
        Cf.set_nation(self.nation_id, self.ctx.guild.id, self.nation)
        self.user_data["items"][item_id] -= 1
        if self.user_data["items"][item_id] == 0:
            del self.user_data["items"][item_id]
        Cf.set_user_data(self.ctx.author.id, self.ctx.guild.id, self.user_data)
        await self.update(interaction)

    async def withdraw(self, interaction, item_id):
        self.update_nation()
        if not item_id in self.nation["items"]:
            await interaction.response.send_message("Cet objet n'est plus dans l'entrepôt. Tu te pensais malin à demander à quelqu'un de retirer cet objet avant de toi même le faire ?", ephemeral=True)
            return

        if item_id in self.user_data["items"]:
            self.user_data["items"][item_id] += 1
        else:
            self.user_data["items"][item_id] = 1
        Cf.set_user_data(self.ctx.author.id, self.ctx.guild.id, self.user_data)
        self.nation["items"][item_id] -= 1
        if self.nation["items"][item_id] == 0:
            del self.nation["items"][item_id]
        Cf.set_nation(self.nation_id, self.ctx.guild.id, self.nation)
        await self.update(interaction)

    @discord.ui.button(label="Précédent", style=discord.ButtonStyle.secondary)
    async def previous(self, interaction, button):
        self.page -= 1
        await self.update(interaction)

    @discord.ui.button(label="Suivant", style=discord.ButtonStyle.secondary)
    async def next(self, interaction, button):
        self.page += 1
        await self.update(interaction)

    @discord.ui.button(label="Déposer un objet", style=discord.ButtonStyle.green)
    async def deposit_button(self, interaction, button):
        if not self.user_data["items"]:
            await interaction.response.send_message("Vous n'avez pas d'objet à déposer", ephemeral=True)
        shop = Cf.get_shop(self.ctx.guild.id)
        items = [
            (item_id, item) for item_id, item in shop.items() if item_id in self.user_data["items"]
        ]

        view = DepositItemView(items, self.deposit)
        embed = discord.Embed(color=discord.Color.blue(), description="Choisis un objet à déposer")
        await interaction.response.edit_message(embed=embed, view=view)

    @discord.ui.button(label="Retour", style=discord.ButtonStyle.secondary)
    async def back(self, interaction, button):
        await self.callback_func(interaction)

class NationFactoryLocation(discord.ui.View):
    def __init__(self, ctx, nation_id, nation, callback_func, location_id):
        super().__init__()
        self.ctx = ctx
        self.nation_id = nation_id
        self.location_id = location_id
        self.nation = nation
        self.callback_func = callback_func
        self.user_data = Cf.get_user_data(self.ctx.author.id, self.ctx.guild.id)
        self.shop = Cf.get_shop(self.ctx.guild.id)
        self.craft = Cf.get_craft(self.ctx.guild.id)
        for member in self.nation["members"]:
            if member["id"] == self.ctx.author.id:
                self.role = member["role"]
                break

    async def update(self, interaction):
        self.update_nation()
        self.update_buttons()
        await interaction.response.edit_message(embed=self.create_embed(), view=self)

    def update_buttons(self):
        self.toggle_button.label = "Désactiver" if self.nation["automation"]["factory"][self.location_id]["state"] in ["ready", "working"] else "Activer"
        self.toggle_button.style = discord.ButtonStyle.red if self.toggle_button.label == "Désactiver" else discord.ButtonStyle.green

    def update_nation(self):
        self.nation = Cf.get_nation(self.nation_id, self.ctx.guild.id)

    def create_embed(self):
        embed = discord.Embed(color=self.nation["color"], title=f"Usine de {self.nation['name']} | Emplacement {self.location_id}", description="")
        location = self.nation["automation"]["factory"][self.location_id]
        recipe_str = get_recipe_str(location["craft"], self.shop, self.craft)
        embed.description += f"""
        - **Automata** : **{self.shop[location["automata"]]["emoji"]} {self.shop[location["automata"]]["name"]}**
        - **Recette assignée** : {recipe_str} / {self.shop[location["automata"]]["use"]["efficiency"]}
        - **Efficacité** : **{self.shop[location["automata"]]["use"]["efficiency"]}**
        - **Statut** : **{state_trad[location["state"]]}**
        """
        embed.set_footer(text="Note : les statuts des automations se mettent à jour toutes les 30 secondes. Soyez patient !")
        return embed

    async def configure(self, interaction, recipe_id):
        self.nation["automation"]["factory"][self.location_id]["craft"] = recipe_id
        if self.nation["automation"]["factory"][self.location_id]["state"] == "working":
            self.nation["automation"]["factory"][self.location_id]["crafting"] = None
            self.nation["automation"]["factory"][self.location_id]["state"] = "ready"
        Cf.set_nation(self.nation_id, self.ctx.guild.id, self.nation)
        await self.update(interaction)

    @discord.ui.button(label="Désactiver", style=discord.ButtonStyle.red)
    async def toggle_button(self, interaction, button):
        if self.nation["automation"]["factory"][self.location_id]["state"] in ["ready", "working"]:
            self.nation["automation"]["factory"][self.location_id]["state"] = "inactive"
            self.nation["automation"]["factory"][self.location_id]["crafting"] = None
        else:
            self.nation["automation"]["factory"][self.location_id]["state"] = "ready"
        Cf.set_nation(self.nation_id, self.ctx.guild.id, self.nation)
        await self.update(interaction)

    @discord.ui.button(label="Configurer la recette", style=discord.ButtonStyle.blurple)
    async def configure_button(self, interaction, button):
        user_data = Cf.get_user_data(self.ctx.author.id, self.ctx.guild.id)
        craft = {}
        for recipe_id, recipe in self.craft.items():
            if recipe_id in user_data["unlocked_recipes"]:
                craft[recipe_id] = recipe
        view = CraftSelection(craft, self.shop, self.configure)
        embed = view.create_embed()
        await interaction.response.edit_message(embed=embed, view=view)

    @discord.ui.button(label="Détruire", style=discord.ButtonStyle.red)
    async def destroy_button(self, interaction, button):
        self.nation["automation"]["factory"][self.location_id] = {}
        Cf.set_nation(self.nation_id, self.ctx.guild.id, self.nation)
        await self.callback_func(interaction)

    @discord.ui.button(label="Retour", style=discord.ButtonStyle.secondary)
    async def back_button(self, interaction, button):
        await self.callback_func(interaction)

class NationFactory(discord.ui.View):
    def __init__(self, ctx, nation_id, nation, callback_func):
        super().__init__()
        self.ctx = ctx
        self.nation_id = nation_id
        self.nation = nation
        self.callback_func = callback_func
        self.user_data = Cf.get_user_data(self.ctx.author.id, self.ctx.guild.id)
        self.shop = Cf.get_shop(self.ctx.guild.id)
        self.craft = Cf.get_craft(self.ctx.guild.id)
        for member in self.nation["members"]:
            if member["id"] == self.ctx.author.id:
                self.role = member["role"]
                break

        options = []
        for i in range(self.nation["upgrades"]["factory"]):
            options.append(discord.SelectOption(label=f"Emplacement {i+1}", value=str(i+1)))
        self.select = discord.ui.Select(options=options)
        self.select.callback = self.select_callback

        self.select.disabled = self.role in ["member", "limited", "mod"]

        self.add_item(self.select)

    async def update(self, interaction):
        self.update_nation()
        await interaction.response.edit_message(embed=self.create_embed(), view=self)

    def update_nation(self):
        self.nation = Cf.get_nation(self.nation_id, self.ctx.guild.id)

    def create_embed(self):
        embed = discord.Embed(color=self.nation["color"], title=f"Usine de {self.nation['name']}", description="")
        for location_id, location in self.nation["automation"]["factory"].items():
            if location:
                recipe_str = get_recipe_str(location["craft"], self.shop, self.craft)
                embed.description += f"""
- **Emplacement {location_id}** :
> **Automata** : **{self.shop[location["automata"]]["emoji"]} {self.shop[location["automata"]]["name"]}**
> **Recette assignée** : {recipe_str} / {self.shop[location["automata"]]["use"]["efficiency"]}
> **Efficacité** : **{self.shop[location["automata"]]["use"]["efficiency"]}**
> **Statut** : **{state_trad[location["state"]]}**
"""
            else:
                embed.description += f"""
- **Emplacement {location_id}** :
> Emplacement libre
"""
        embed.set_footer(text="Note : les statuts des automations se mettent à jour toutes les 30 secondes. Soyez patient !")
        return embed

    async def select_callback(self, interaction):
        location_id = self.select.values[0]
        if not self.nation["automation"]["factory"][location_id]:
            await interaction.response.send_message("Ce emplacement est vide, ajoutez-y un automata depuis votre inventaire (/inventory).", ephemeral=True)
            return
        view = NationFactoryLocation(self.ctx, self.nation_id, self.nation, self.update, location_id)
        embed = view.create_embed()
        await interaction.response.edit_message(embed=embed, view=view)

    @discord.ui.button(label="Retour", style=discord.ButtonStyle.secondary)
    async def back_button(self, interaction, button):
        await self.callback_func(interaction)

class NationFarmLocation(discord.ui.View):
    def __init__(self, ctx, nation_id, nation, callback_func, location_id):
        super().__init__()
        self.ctx = ctx
        self.nation_id = nation_id
        self.location_id = location_id
        self.nation = nation
        self.callback_func = callback_func
        self.user_data = Cf.get_user_data(self.ctx.author.id, self.ctx.guild.id)
        self.shop = Cf.get_shop(self.ctx.guild.id)
        self.gather = Cf.get_gather(self.ctx.guild.id)
        for member in self.nation["members"]:
            if member["id"] == self.ctx.author.id:
                self.role = member["role"]
                break

    async def update(self, interaction):
        self.update_nation()
        self.update_buttons()
        await interaction.response.edit_message(embed=self.create_embed(), view=self)

    def update_buttons(self):
        self.toggle_button.label = "Désactiver" if self.nation["automation"]["farm"][self.location_id]["state"] in ["ready", "working"] else "Activer"
        self.toggle_button.style = discord.ButtonStyle.red if self.toggle_button.label == "Désactiver" else discord.ButtonStyle.green

    def update_nation(self):
        self.nation = Cf.get_nation(self.nation_id, self.ctx.guild.id)

    def create_embed(self):
        embed = discord.Embed(color=self.nation["color"], title=f"Ferme de {self.nation['name']} | Emplacement {self.location_id}", description="")
        location = self.nation["automation"]["farm"][self.location_id]
        embed.description += f"""
- **Automata** : **{self.shop[location["automata"]]["emoji"]} {self.shop[location["automata"]]["name"]}**
- **Endroit assigné** : {f"**{self.gather[location["place"]]["name"]}**" if location["place"] else "*Aucun endroit*"} | {self.gather[location["place"]]["duration"] if location["place"] else "0s"} / {self.shop[location["automata"]]["use"]["efficiency"]}
- **Efficacité** : **{self.shop[location["automata"]]["use"]["efficiency"]}**
- **Statut** : **{state_trad[location["state"]]}**
        """
        embed.set_footer(text="Note : les statuts des automations se mettent à jour toutes les 30 secondes. Soyez patient !")
        return embed

    async def configure(self, interaction, place_id):
        self.nation["automation"]["farm"][self.location_id]["place"] = place_id
        if self.nation["automation"]["farm"][self.location_id]["state"] == "working":
            self.nation["automation"]["farm"][self.location_id]["gathering"] = None
            self.nation["automation"]["farm"][self.location_id]["state"] = "ready"
        Cf.set_nation(self.nation_id, self.ctx.guild.id, self.nation)
        await self.update(interaction)

    @discord.ui.button(label="Désactiver", style=discord.ButtonStyle.red)
    async def toggle_button(self, interaction, button):
        if self.nation["automation"]["farm"][self.location_id]["state"] in ["ready", "working"]:
            self.nation["automation"]["farm"][self.location_id]["state"] = "inactive"
            self.nation["automation"]["farm"][self.location_id]["gathering"] = None
        else:
            self.nation["automation"]["farm"][self.location_id]["state"] = "ready"
        Cf.set_nation(self.nation_id, self.ctx.guild.id, self.nation)
        await self.update(interaction)

    @discord.ui.button(label="Configurer l'endroit", style=discord.ButtonStyle.blurple)
    async def configure_button(self, interaction, button):
        places = [(place_id, place) for place_id, place in self.gather.items()]
        view = PlaceSelection(places, self.configure)
        embed = discord.Embed(color=discord.Color.blue(), description="Choisissez un endroit à exploiter...")
        await interaction.response.edit_message(embed=embed, view=view)

    @discord.ui.button(label="Détruire", style=discord.ButtonStyle.red)
    async def destroy_button(self, interaction, button):
        self.nation["automation"]["farm"][self.location_id] = {}
        Cf.set_nation(self.nation_id, self.ctx.guild.id, self.nation)
        await self.callback_func(interaction)

    @discord.ui.button(label="Retour", style=discord.ButtonStyle.secondary)
    async def back_button(self, interaction, button):
        await self.callback_func(interaction)

class NationFarm(discord.ui.View):
    def __init__(self, ctx, nation_id, nation, callback_func):
        super().__init__()
        self.ctx = ctx
        self.nation_id = nation_id
        self.nation = nation
        self.callback_func = callback_func
        self.user_data = Cf.get_user_data(self.ctx.author.id, self.ctx.guild.id)
        self.shop = Cf.get_shop(self.ctx.guild.id)
        self.gather = Cf.get_gather(self.ctx.guild.id)
        for member in self.nation["members"]:
            if member["id"] == self.ctx.author.id:
                self.role = member["role"]
                break

        options = []
        for i in range(self.nation["upgrades"]["farm"]):
            options.append(discord.SelectOption(label=f"Emplacement {i+1}", value=str(i+1)))
        self.select = discord.ui.Select(options=options)
        self.select.callback = self.select_callback

        self.select.disabled = self.role in ["member", "limited", "mod"]

        self.add_item(self.select)

    async def update(self, interaction):
        self.update_nation()
        await interaction.response.edit_message(embed=self.create_embed(), view=self)

    def update_nation(self):
        self.nation = Cf.get_nation(self.nation_id, self.ctx.guild.id)

    def create_embed(self):
        embed = discord.Embed(color=self.nation["color"], title=f"Ferme de {self.nation['name']}", description="")
        for location_id, location in self.nation["automation"]["farm"].items():
            if location:
                embed.description += f"""
- **Emplacement {location_id}** :
> **Automata** : **{self.shop[location["automata"]]["emoji"]} {self.shop[location["automata"]]["name"]}**
> **Endroit assigné** : {f"**{self.gather[location["place"]]["name"]}**" if location["place"] else "*Aucun endroit*"} | {self.gather[location["place"]]["duration"] if location["place"] else "0s"} / {self.shop[location["automata"]]["use"]["efficiency"]}
> **Efficacité** : **{self.shop[location["automata"]]["use"]["efficiency"]}**
> **Statut** : **{state_trad[location["state"]]}**
"""
            else:
                embed.description += f"""
- **Emplacement {location_id}** :
> Emplacement libre
"""
        embed.set_footer(text="Note : les statuts des automations se mettent à jour toutes les 30 secondes. Soyez patient !")
        return embed

    async def select_callback(self, interaction):
        location_id = self.select.values[0]
        if not self.nation["automation"]["farm"][location_id]:
            await interaction.response.send_message("Ce emplacement est vide, ajoutez-y un automata depuis votre inventaire (/inventory).", ephemeral=True)
            return
        view = NationFarmLocation(self.ctx, self.nation_id, self.nation, self.update, location_id)
        embed = view.create_embed()
        await interaction.response.edit_message(embed=embed, view=view)

    @discord.ui.button(label="Retour", style=discord.ButtonStyle.secondary)
    async def back_button(self, interaction, button):
        await self.callback_func(interaction)

class NationOnlineShopLocation(discord.ui.View):
    def __init__(self, ctx, nation_id, nation, callback_func, location_id):
        super().__init__()
        self.ctx = ctx
        self.nation_id = nation_id
        self.location_id = location_id
        self.nation = nation
        self.callback_func = callback_func
        self.user_data = Cf.get_user_data(self.ctx.author.id, self.ctx.guild.id)
        self.shop = Cf.get_shop(self.ctx.guild.id)
        for member in self.nation["members"]:
            if member["id"] == self.ctx.author.id:
                self.role = member["role"]
                break

    async def update(self, interaction):
        self.update_nation()
        self.update_buttons()
        await interaction.response.edit_message(embed=self.create_embed(), view=self)

    def update_buttons(self):
        self.toggle_button.label = "Désactiver" if self.nation["automation"]["online_shop"][self.location_id]["state"] in ["ready", "working"] else "Activer"
        self.toggle_button.style = discord.ButtonStyle.red if self.toggle_button.label == "Désactiver" else discord.ButtonStyle.green

    def update_nation(self):
        self.nation = Cf.get_nation(self.nation_id, self.ctx.guild.id)

    def create_embed(self):
        embed = discord.Embed(color=self.nation["color"], title=f"Boutique en ligne de {self.nation['name']} | Emplacement {self.location_id}", description="")
        location = self.nation["automation"]["online_shop"][self.location_id]
        embed.description += f"""
- **Automata** : **{self.shop[location["automata"]]["emoji"]} {self.shop[location["automata"]]["name"]}**
- **Objet assigné** : **{self.shop[location["item"]]["emoji"] if location["item"] else ""} {self.shop[location["item"]]["name"] if location["item"] else "***Aucun objet***"}** | {self.shop[location["item"]]["sell_price"] if location["item"] else "0"}{flamcoin_symbol} x {self.shop[location["automata"]]["use"]["efficiency"]}
- **Efficacité** : **{self.shop[location["automata"]]["use"]["efficiency"]}**
- **Statut** : **{state_trad[location["state"]]}**
        """
        embed.set_footer(text="Note : les statuts des automations se mettent à jour toutes les 30 secondes. Soyez patient !")
        return embed

    async def configure(self, interaction, item_id):
        self.nation["automation"]["online_shop"][self.location_id]["item"] = item_id
        Cf.set_nation(self.nation_id, self.ctx.guild.id, self.nation)
        await self.update(interaction)

    @discord.ui.button(label="Désactiver", style=discord.ButtonStyle.red)
    async def toggle_button(self, interaction, button):
        if self.nation["automation"]["online_shop"][self.location_id]["state"] in ["ready", "working"]:
            self.nation["automation"]["online_shop"][self.location_id]["state"] = "inactive"
        else:
            self.nation["automation"]["online_shop"][self.location_id]["state"] = "ready"
        Cf.set_nation(self.nation_id, self.ctx.guild.id, self.nation)
        await self.update(interaction)

    @discord.ui.button(label="Configurer l'objet", style=discord.ButtonStyle.blurple)
    async def configure_button(self, interaction, button):
        valid_item = None
        for item_id in self.nation["items"]:
            item = self.shop[item_id]
            if item["sellable"]:
                valid_item = item_id
                break
        if not valid_item:
            await interaction.response.send_message("Vous n'avez aucun objet à vendre dans votre entrepôt", ephemeral=True)
            return
        view = ItemSelectionWarehouse(self.ctx, self.nation_id, self.nation, self.configure)
        embed = view.create_embed()
        await interaction.response.edit_message(embed=embed, view=view)

    @discord.ui.button(label="Détruire", style=discord.ButtonStyle.red)
    async def destroy_button(self, interaction, button):
        self.nation["automation"]["online_shop"][self.location_id] = {}
        Cf.set_nation(self.nation_id, self.ctx.guild.id, self.nation)
        await self.callback_func(interaction)

    @discord.ui.button(label="Retour", style=discord.ButtonStyle.secondary)
    async def back_button(self, interaction, button):
        await self.callback_func(interaction)

class NationOnlineShop(discord.ui.View):
    def __init__(self, ctx, nation_id, nation, callback_func):
        super().__init__()
        self.ctx = ctx
        self.nation_id = nation_id
        self.nation = nation
        self.callback_func = callback_func
        self.user_data = Cf.get_user_data(self.ctx.author.id, self.ctx.guild.id)
        self.shop = Cf.get_shop(self.ctx.guild.id)
        for member in self.nation["members"]:
            if member["id"] == self.ctx.author.id:
                self.role = member["role"]
                break

        options = []
        for i in range(self.nation["upgrades"]["online_shop"]):
            options.append(discord.SelectOption(label=f"Emplacement {i+1}", value=str(i+1)))
        self.select = discord.ui.Select(options=options)
        self.select.callback = self.select_callback

        self.select.disabled = self.role in ["member", "limited", "mod"]

        self.add_item(self.select)

    async def update(self, interaction):
        self.update_nation()
        await interaction.response.edit_message(embed=self.create_embed(), view=self)

    def update_nation(self):
        self.nation = Cf.get_nation(self.nation_id, self.ctx.guild.id)

    def create_embed(self):
        embed = discord.Embed(color=self.nation["color"], title=f"Boutique en ligne de {self.nation['name']}", description="")
        for location_id, location in self.nation["automation"]["online_shop"].items():
            if location:
                embed.description += f"""
- **Emplacement {location_id}** :
> **Automata** : **{self.shop[location["automata"]]["emoji"]} {self.shop[location["automata"]]["name"]}**
> **Objet assigné** : **{self.shop[location["item"]]["emoji"] if location["item"] else ""} {self.shop[location["item"]]["name"] if location["item"] else "***Aucun objet***"}** | {self.shop[location["item"]]["sell_price"] if location["item"] else "0"}{flamcoin_symbol} x {self.shop[location["automata"]]["use"]["efficiency"]}
> **Efficacité** : **{self.shop[location["automata"]]["use"]["efficiency"]}**
> **Statut** : **{state_trad[location["state"]]}**
"""
            else:
                embed.description += f"""
- **Emplacement {location_id}** :
> Emplacement libre
"""
        embed.set_footer(text="Note : les statuts des automations se mettent à jour toutes les 30 secondes. Soyez patient !")
        return embed

    async def select_callback(self, interaction):
        location_id = self.select.values[0]
        if not self.nation["automation"]["online_shop"][location_id]:
            await interaction.response.send_message("Ce emplacement est vide, ajoutez-y un automata depuis votre inventaire (/inventory).", ephemeral=True)
            return
        view = NationOnlineShopLocation(self.ctx, self.nation_id, self.nation, self.update, location_id)
        embed = view.create_embed()
        await interaction.response.edit_message(embed=embed, view=view)

    @discord.ui.button(label="Retour", style=discord.ButtonStyle.secondary)
    async def back_button(self, interaction, button):
        await self.callback_func(interaction)

class NationSettings(discord.ui.View):
    def __init__(self, ctx, nation_id, nation, callback_func):
        super().__init__()
        self.ctx = ctx
        self.nation_id = nation_id
        self.nation = nation
        self.callback_func = callback_func
        for member in self.nation["members"]:
            if member["id"] == self.ctx.author.id:
                self.role = member["role"]
                break
        self.disolve_nation_button.disabled = self.role != "leader"

    def create_embed(self):
        embed = discord.Embed(color=self.nation["color"], title="Paramètres", description=f"""
- Nom : {self.nation["name"]}
- URL de l'icône : {self.nation["icon_url"]}
- Couleur : #{hex(self.nation["color"]).removesuffix("0x")}
""")
        return embed

    async def update(self, interaction):
        await interaction.response.edit_message(view=self, embed=self.create_embed())

    async def change_name(self, interaction, name):
        if len(name) > 50:
            await interaction.response.send_message("La limite de charactères est de 50", ephemeral=True)
            return
        self.nation["name"] = name
        await self.update(interaction)

    async def change_icon_url(self, interaction, url):
        url = url.strip()
        if not is_valid_url(url):
            await interaction.response.send_message("URL invalide", ephemeral=True)
            return
        self.nation["icon_url"] = url
        await self.update(interaction)

    async def change_color(self, interaction, color):
        color = color.removeprefix("#").removeprefix("0x")
        if not len(color) == 6:
            await interaction.response.send_message("Votre nombre hexadécimal n'est pas valide")
            return
        try:
            color = int(color, 16)
        except ValueError:
            await interaction.response.send_message("Votre nombre hexadécimal n'est pas valide")
            return
        self.nation["color"] = color
        await self.update(interaction)

    @discord.ui.button(label="Changer le nom", style=discord.ButtonStyle.green)
    async def change_name_button(self, interaction, button):
        modal = StringModal("Renommer la nation", "Nouveau nom", "Les troubadours...", self.change_name)
        await interaction.response.send_modal(modal)

    @discord.ui.button(label="Changer l'URL de l'icône", style=discord.ButtonStyle.green)
    async def change_icon_url_button(self, interaction, button):
        modal = StringModal("Changer l'icône", "URL de l'image", "https://...", self.change_icon_url)
        await interaction.response.send_modal(modal)

    @discord.ui.button(label="Changer la couleur", style=discord.ButtonStyle.green)
    async def change_color_button(self, interaction, button):
        modal = StringModal("Changer la couleur", "Code Hexadécimal de la couleur", "#52f79a", self.change_color)
        await interaction.response.send_modal(modal)

    @discord.ui.button(label="Dissoudre la nation", style=discord.ButtonStyle.red)
    async def disolve_nation_button(self, interaction, button):
        nations = Cf.get_nations(interaction.guild.id)
        del nations[self.nation_id]
        Cf.set_nations(interaction.guild.id, nations)
        for member in self.nation["members"]:
            user_data = Cf.get_user_data(member["id"], interaction.guild.id)
            user_data["nation"] = None
            Cf.set_user_data(member["id"], interaction.guild.id, user_data)
        await interaction.response.edit_message(view=None, embed=None, content="Vous avez dissous la nation")

    @discord.ui.button(label="Sauvegarder", style=discord.ButtonStyle.blurple)
    async def save_button(self, interaction, button):
        new_nation = Cf.get_nation(self.nation_id, self.ctx.guild.id)
        new_nation["name"] = self.nation["name"]
        new_nation["icon_url"] = self.nation["icon_url"]
        new_nation["color"] = self.nation["color"]
        Cf.set_nation(self.nation_id, interaction.guild.id, new_nation)
        await self.callback_func(interaction)

class NationPanel(discord.ui.View):
    def __init__(self, bot, ctx):
        super().__init__()
        self.bot = bot
        self.ctx = ctx
        self.user_data = Cf.get_user_data(self.ctx.author.id, self.ctx.guild.id)
        self.nation_id = self.user_data["nation"]
        self.nation = Cf.get_nation(self.nation_id, self.ctx.guild.id)
        for member in self.nation["members"]:
            if member["id"] == self.ctx.author.id:
                self.role = member["role"]
                break
        self.update_buttons()

    async def update(self, interaction):
        self.update_buttons()
        self.nation = Cf.get_nation(self.nation_id, self.ctx.guild.id)
        for member in self.nation["members"]:
            if member["id"] == self.ctx.author.id:
                self.role = member["role"]
                break
        await interaction.response.edit_message(view=self, embed=self.create_embed())

    def update_buttons(self):
        self.invite_member_button.disabled = self.role == "limited"
        self.settings_button.disabled = not self.role in ["leader", "admin"]
        self.bank_button.disabled = self.nation["upgrades"]["bank"] == 0
        self.warehouse_button.disabled = self.nation["upgrades"]["warehouse"] == 0
        self.factory_button .disabled = self.nation["upgrades"]["factory"] == 0
        self.farm_button.disabled = self.nation["upgrades"]["farm"] == 0
        self.online_shop_button.disabled = self.nation["upgrades"]["online_shop"] == 0
        self.quit_nation_button.disabled = self.role == "leader"

    def create_embed(self):
        warehouse_items = [(item_id, amount) for item_id, amount in self.nation["items"].items()]
        warehouse_items.sort(key=lambda x: x[1], reverse=True)
        warehouse_items = warehouse_items[:5]
        warehouse_items_str = ""
        shop = Cf.get_shop(self.ctx.guild.id)
        for item_id, amount in warehouse_items:
            item = shop[item_id]
            warehouse_items_str += f"> **{item["emoji"]} {item["name"]}** : **{amount}**\n"
        if len(self.nation["items"]) > 5:
            warehouse_items_str+="> Et plus...\n"

        members = self.nation["members"]
        members_str = ""
        for member in members[:10]:
            user_id = member["id"]
            role = member["role"]
            members_str+=f"> <@{user_id}> : **{role_trad[role]}**\n"
        if len(members) > 10:
            members_str+="> Et plus..."
        members_str = members_str.removesuffix("\n")

        embed = discord.Embed(color=self.nation["color"], title=self.nation["name"], description=f"""
## **Améliorations** :

- Banque : Niveau **{self.nation["upgrades"]["bank"]}**
> Argent stocké : **{self.nation["money"]}{flamcoin_symbol}**
- Entrepôt : Niveau **{self.nation["upgrades"]["warehouse"]}**
{warehouse_items_str}- Usine : Niveau **{self.nation["upgrades"]["factory"]}**
- Ferme : Niveau **{self.nation["upgrades"]["farm"]}**
- Boutique en ligne : Niveau **{self.nation["upgrades"]["online_shop"]}**

## **Membres**
{members_str}
""")
        embed.set_thumbnail(url=self.nation["icon_url"])
        return embed

    @discord.ui.button(label="Inviter un membre", style=discord.ButtonStyle.green)
    async def invite_member_button(self, interaction, button):
        view = InviteView(self.bot, self.nation_id, self.update)
        embed = discord.Embed(color=self.nation["color"], description="Qui voulez-vous inviter ?")
        await interaction.response.edit_message(view=view, embed=embed)

    @discord.ui.button(label="Voir les membres", style=discord.ButtonStyle.blurple)
    async def view_members_button(self, interaction, button):
        view = NationMembers(self.ctx, self.nation_id, self.nation, self.update)
        await interaction.response.edit_message(view=view, embed=view.create_embed())

    @discord.ui.button(label="Banque", style=discord.ButtonStyle.green)
    async def bank_button(self, interaction, button):
        view = NationBank(self.ctx, self.nation_id, self.nation, self.update)
        embed = view.create_embed()
        await interaction.response.edit_message(view=view, embed=embed)

    @discord.ui.button(label="Entrepôt", style=discord.ButtonStyle.green)
    async def warehouse_button(self, interaction, button):
        view = NationWarehouse(self.ctx, self.nation_id, self.nation, self.update)
        embed = view.create_embed()
        await interaction.response.edit_message(view=view, embed=embed)

    @discord.ui.button(label="Usine", style=discord.ButtonStyle.green)
    async def factory_button(self, interaction, button):
        view = NationFactory(self.ctx, self.nation_id, self.nation, self.update)
        embed = view.create_embed()
        await interaction.response.edit_message(view=view, embed=embed)

    @discord.ui.button(label="Ferme", style=discord.ButtonStyle.green)
    async def farm_button(self, interaction, button):
        view = NationFarm(self.ctx, self.nation_id, self.nation, self.update)
        embed = view.create_embed()
        await interaction.response.edit_message(view=view, embed=embed)

    @discord.ui.button(label="Boutique en ligne", style=discord.ButtonStyle.green)
    async def online_shop_button(self, interaction, button):
        view = NationOnlineShop(self.ctx, self.nation_id, self.nation, self.update)
        embed = view.create_embed()
        await interaction.response.edit_message(view=view, embed=embed)

    @discord.ui.button(label="Paramètres", style=discord.ButtonStyle.secondary)
    async def settings_button(self, interaction, button):
        view = NationSettings(self.ctx, self.nation_id, self.nation, self.update)
        await interaction.response.edit_message(view=view, embed=view.create_embed())

    @discord.ui.button(label="Quitter la nation", style=discord.ButtonStyle.red)
    async def quit_nation_button(self, interaction, button):
        for member in self.nation["members"]:
            if member["id"] == self.ctx.author.id:
                kick_member = member
                break
        self.nation["members"].remove(kick_member)
        self.user_data["nation"] = None
        Cf.set_user_data(self.ctx.author.id, self.ctx.guild.id, self.user_data)
        Cf.set_nation(self.nation_id, self.ctx.guild.id, self.nation)
        await interaction.response.edit_message(embed=None, view=None, content="Vous avez quitté la nation")

class Nation(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @guild_only()
    @commands.hybrid_command()
    async def nation(self, ctx):
        """
        Permet d'accéder au panel de la nation
        :param ctx:
        :return:
        """
        config = Cf.get_config(ctx.guild.id)
        if not config["enable_nation"]:
            await ctx.send(embed=discord.Embed(color=discord.Color.red(), description=f"Désolé, mais les nations ne sont pas activées sur ce serveur !"), ephemeral=True)
            return

        user_data = Cf.get_user_data(ctx.author.id, ctx.guild.id)
        if not user_data["nation"]:
            await ctx.send(embed=discord.Embed(color=discord.Color.red(), description=f"Vous n'êtes dans aucune nation. Créez une nation ou rejoignez-en une."), ephemeral=True)
            return

        view = NationPanel(self.bot, ctx)
        embed = view.create_embed()
        await ctx.send(view=view, embed=embed, ephemeral=True)


async def setup(bot):
    await bot.add_cog(Nation(bot))