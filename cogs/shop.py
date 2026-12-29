import discord
import os
from discord.app_commands import guild_only
from discord.ext import commands
import bot_package.custom_func as Cf
from bot_package.data import flamcoin_symbol, automatic_message
import re
import emoji

def is_discord_emoji(s: str) -> bool:
    return bool(re.fullmatch(r'<a?:[a-zA-Z0-9_]+:\d+>', s))

def is_emoji(s: str):
    return s in emoji.EMOJI_DATA or is_discord_emoji(s)

def translate_use_type(use_type):
    return {
        "add_xp": "Ajouter de l'XP",
        "mult_xp": "Multiplier l'XP",
        "mult_money": "Multiplier l'argent",
        "add_role": "Ajouter un rôle",
        "create_nation": "Créer une nation",
        "upgrade_nation": "Améliorer la nation",
        "automate": "Automatiser",
        "unlock_recipe": "Débloquer une recette",
        "none": "Rien (juste un texte)"
    }[use_type]

def translation_upgrade_type(upgrade_type):
    return {
        "bank": "Banque",
        "warehouse": "Entrepôt",
        "factory": "Usine",
        "farm": "Ferme",
        "online_shop": "Boutique en ligne"
    }[upgrade_type]

def description_upgrade_type(upgrade_type):
    return {
        "bank": "Permet de stocker de l'argent",
        "warehouse": "Permet de stocker des objets",
        "factory": "Permet d'automatiser la fabrication",
        "farm": "Permet d'automatiser la récolte",
        "online_shop": "Permet d'automatiser la vente"
    }.get(upgrade_type)

def get_recipe_str(recipe_id, shop, craft, markdown=True):
    if recipe_id is None:
        return "*Aucune recette | 0s*" if markdown else "Aucune recette | 0s"
    try:
        recipe = craft[recipe_id]
    except KeyError:
        print(craft)
        print(recipe_id)
        print(type(recipe_id))
        raise KeyError("Ya pas la recette dans craft")
    input_str = ""
    for item_id, amount in recipe["input"].items():
        item = shop[item_id]
        input_str += f"**{item["emoji"]} {item["name"]} x {amount}** + " if markdown else f"{item["emoji"]} {item["name"]} x {amount} + "
    input_str = input_str.removesuffix(" + ")

    output_str = ""
    for item_id, amount in recipe["output"].items():
        item = shop[item_id]
        output_str += f"**{item["emoji"]} {item["name"]} x {amount}** + " if markdown else f"{item["emoji"]} {item["name"]} x {amount} + "
    output_str = output_str.removesuffix(" + ")

    return f"{input_str} -> {output_str} | {recipe["duration"]}"

class ShopSelect(discord.ui.Select):
    def __init__(self, items, page=0, action="buy", ctx=None):
        self.ctx = ctx
        self.items = items
        self.page = page
        self.action = action

        start = page * 25
        page_items = items[start:start + 25]

        options = [
            discord.SelectOption(
                label=item["name"][:100],
                value=str(item_id),
                description=item["description"][:95]+" | "+(str(item["price"]) if action!="sell" else str(item["sell_price"]))+flamcoin_symbol or None,
                emoji=item["emoji"] or None
            )
            for item_id, item in page_items
        ]

        super().__init__(
            placeholder="Choisis un objet...",
            options=options
        )

    async def callback(self, interaction: discord.Interaction):
        if self.action=="buy":
            item = self.values[0]
            id = item
            item = Cf.get_shop(interaction.guild_id)[item]
            price = item["price"]
            user = interaction.user
            user_data = Cf.get_user_data(user.id, interaction.guild_id)
            wallet = user_data["money"]
            if wallet > price:
                user_data["money"] -= price
                if not id in user_data["items"]:
                    user_data["items"][id] = 1
                else:
                    user_data["items"][id] += 1
                Cf.set_user_data(user.id, interaction.guild_id, user_data)
                embed = discord.Embed(color=discord.Color.blue(), title="Merci pour votre achat !",
                                      description=f"Revenez plus tard ! {"Utilisez votre nouvel objet avec /inventory !" if item["usable"] else ""}")
                buyable_items = [
                    (item_id, item)
                    for item_id, item in Cf.get_shop(interaction.guild_id).items()
                    if item["buyable"]
                ]
                await interaction.response.edit_message(view=ShopPurchaseView(buyable_items))
                await interaction.followup.send(embed=embed, ephemeral=True)
            else:
                embed = discord.Embed(color=discord.Color.red(), title="Vous n'avez pas assez d'argent pour acheter ça",
                                      description=f"Cet objet coûte {price}{flamcoin_symbol} mais vous n'en avez que {wallet}.")
                buyable_items = [
                    (item_id, item)
                    for item_id, item in Cf.get_shop(interaction.guild_id).items()
                    if item["buyable"]
                ]
                await interaction.response.edit_message(view=ShopPurchaseView(buyable_items))
                await interaction.followup.send(embed=embed, ephemeral=True)
        elif self.action=="sell":
            item_id = self.values[0]
            shop = Cf.get_shop(interaction.guild.id)
            item = shop[item_id]
            sell_price = item["sell_price"]
            user_data = Cf.get_user_data(interaction.user.id, interaction.guild_id)
            if not item_id in user_data["items"]:
                await interaction.response.send_message("Vous n'avez plus cet objet", ephemeral=True)
                return
            user_data["money"] += sell_price
            user_data["items"][item_id] -= 1
            if user_data["items"][item_id] == 0:
                del user_data["items"][item_id]
            Cf.set_user_data(interaction.user.id, interaction.guild.id, user_data)
            embed = discord.Embed(color=discord.Color.blue(), title="Merci pour votre vente !", description=f"Vous avez bien vendu votre **{item["emoji"]} {item["name"]}** pour **{sell_price}{flamcoin_symbol}** !")
            user_data = Cf.get_user_data(interaction.user.id, interaction.guild_id)
            shop = Cf.get_shop(interaction.guild_id)
            allow = False
            for item_id in user_data["items"]:
                item = shop[item_id]
                if item["sellable"]:
                    allow = True
                    break
            if not allow:
                await interaction.response.edit_message(embed=discord.Embed(color=discord.Color.red(), description="Vous n'avez rien à vendre"),view=None)
                return

            items = [(item_id, item) for item_id, item in shop.items() if
                     item["sellable"] and item_id in user_data["items"]]
            view = ShopPurchaseView(items, "sell")
            await interaction.response.edit_message(view=view)
            await interaction.followup.send(embed=embed, ephemeral=True)

class ShopPurchaseView(discord.ui.View):
    def __init__(self, items, action="buy"):
        super().__init__(timeout=180)
        self.action = action
        self.items = items
        self.page = 0
        self.max_pages = max(1, (len(items) + 24) // 25)

        self.select = ShopSelect(items, self.page, self.action)
        self.add_item(self.select)

        self.update_buttons()

    def update_buttons(self):
        self.previous.disabled = self.page == 0
        self.next.disabled = self.page >= self.max_pages - 1

    async def change_page(self, interaction, page):
        self.page = page

        self.remove_item(self.select)
        self.select = ShopSelect(self.items, self.page, self.action)
        self.add_item(self.select)

        self.update_buttons()

        await interaction.response.edit_message(view=self)

    @discord.ui.button(label="Précédent", style=discord.ButtonStyle.secondary)
    async def previous(self, interaction, button):
        await self.change_page(interaction, self.page - 1)

    @discord.ui.button(label="Suivant", style=discord.ButtonStyle.secondary)
    async def next(self, interaction, button):
        await self.change_page(interaction, self.page + 1)

class StringModal(discord.ui.Modal):
    def __init__(self, title, label, placeholder, description, callback_func):
        super().__init__(title=title)
        self.text_input = discord.ui.TextInput(placeholder=placeholder)
        self.add_item(
            discord.ui.Label(
                text=label,
                component=self.text_input,
                description=description
            )
        )
        self.callback_func = callback_func

    async def on_submit(self, interaction):
        await self.callback_func(interaction, self.text_input.value)

class RoleSelect(discord.ui.Select):
    def __init__(self, roles: list[discord.Role], page, callback_func):
        options = [discord.SelectOption(label=role.name, value=str(role.id)) for role in roles[page*25:page*25+25]]
        super().__init__(options=options, placeholder="Choisissez un rôle")
        self.callback_func = callback_func

    async def callback(self, interaction):
        await self.callback_func(interaction, int(self.values[0]))

class RoleSelection(discord.ui.View):
    def __init__(self, ctx: commands.Context, callback_func):
        super().__init__()
        self.ctx = ctx
        self.callback_func = callback_func

        self.roles = list(self.ctx.guild.roles)

        self.page = 0
        self.max_pages = max(1, (len(self.roles) + 24) // 25)

        self.select = RoleSelect(self.roles, self.page, self.callback_func)
        self.add_item(self.select)

        self.update_buttons()

    def update_buttons(self):
        self.previous.disabled = self.page == 0
        self.next.disabled = self.page >= self.max_pages - 1

    def update_select(self):
        self.remove_item(self.select)
        self.select = RoleSelect(self.roles, self.page, self.callback_func)
        self.add_item(self.select)

    async def update(self, interaction):
        self.update_buttons()
        await interaction.response.edit_message(view=self)

    @discord.ui.button(label="Précédent", style=discord.ButtonStyle.secondary)
    async def previous(self, interaction, button):
        self.page -= 1
        self.update(interaction)

    @discord.ui.button(label="Suivant", style=discord.ButtonStyle.secondary)
    async def next(self, interaction, button):
        self.page += 1
        self.update(interaction)

class RecipeSelect(discord.ui.Select):
    def __init__(self, craft, page, callback_func, shop):
        options = [discord.SelectOption(label=get_recipe_str(recipe_id, shop, craft, markdown=False), value=recipe_id) for recipe_id in list(craft.keys())[page*25:page*25+25]]
        super().__init__(options=options, placeholder="Choisissez une recette")
        self.callback_func = callback_func

    async def callback(self, interaction):
        await self.callback_func(interaction, self.values[0])

class RecipeSelection(discord.ui.View):
    def __init__(self, ctx: commands.Context, callback_func):
        super().__init__()
        self.ctx = ctx
        self.callback_func = callback_func

        self.craft = Cf.get_craft(ctx.guild.id)
        self.shop = Cf.get_shop(ctx.guild.id)

        self.page = 0
        self.max_pages = max(1, (len(self.craft) + 24) // 25)

        self.select = RecipeSelect(self.craft, self.page, self.callback_func, self.shop)
        self.add_item(self.select)

        self.update_buttons()

    def update_buttons(self):
        self.previous.disabled = self.page == 0
        self.next.disabled = self.page >= self.max_pages - 1

    def update_select(self):
        self.remove_item(self.select)
        self.select = RoleSelect(self.craft, self.page, self.callback_func)
        self.add_item(self.select)

    async def update(self, interaction):
        self.craft = Cf.get_craft(self.ctx.guild.id)
        self.shop = Cf.get_shop(self.ctx.guild.id)
        self.update_buttons()
        await interaction.response.edit_message(view=self)

    @discord.ui.button(label="Précédent", style=discord.ButtonStyle.secondary)
    async def previous(self, interaction, button):
        self.page -= 1
        self.update(interaction)

    @discord.ui.button(label="Suivant", style=discord.ButtonStyle.secondary)
    async def next(self, interaction, button):
        self.page += 1
        self.update(interaction)

class ItemSelect(discord.ui.Select):
    def __init__(self, items, page, items_per_page, callback_func, placeholder="Choisissez un objet"):
        self.callback_func = callback_func
        options = []
        start = page * items_per_page
        end = start + items_per_page
        for item_id, item in list(items)[start:end]:
            options.append(discord.SelectOption(label=item["name"], value=item_id, emoji=item["emoji"], description=item["description"]))
        super().__init__(options=options, placeholder=placeholder)

    async def callback(self, interaction):
        await self.callback_func(interaction, self.values[0])

class UpgradeTypeSelection(discord.ui.View):
    def __init__(self, upgrades, callback_func):
        super().__init__()
        options = [discord.SelectOption(label=translation_upgrade_type(upgrade_type), value=upgrade_type, description=description_upgrade_type(upgrade_type)) for upgrade_type in upgrades]
        self.select = discord.ui.Select(options=options, placeholder="Choisissez un type d'amélioration/automata")
        self.select.callback = self.callback
        self.add_item(self.select)
        self.callback_func = callback_func

    async def callback(self, interaction):
        await self.callback_func(interaction, self.select.values[0])

class ItemEditionUse(discord.ui.View):
    change_use_type_select = None
    def __init__(self, ctx, item, callback_func):
        super().__init__()
        self.ctx = ctx
        self.item = item
        self.components = []
        self.callback_func = callback_func
        self.update_components()

    async def update(self, interaction):
        self.update_components()
        await interaction.response.edit_message(embed=self.create_embed(), view=self)

    def update_components(self):
        for component in self.components:
            self.remove_item(component)
        self.components.clear()
        if not self.item["usable"]:
            button = discord.ui.Button(label="Rendre Utilisable", style=discord.ButtonStyle.green)
            button.callback = self.make_usable
            self.components.append(button)
        else:
            select = discord.ui.Select(options=[
                discord.SelectOption(label=translate_use_type(use_type), value=use_type) for use_type in
            ["add_xp", "mult_xp", "mult_money", "add_role", "create_nation", "upgrade_nation", "automate", "unlock_recipe", "none"]
            ], placeholder="Changer le type d'utilisation")
            select.callback = self.change_use_type
            self.change_use_type_select = select
            self.components.append(select)

            message_button = discord.ui.Button(label="Message d'utilisation", style=discord.ButtonStyle.blurple)
            message_button.callback = self.change_use_message_modal
            self.components.append(message_button)

            if self.item["use"]["type"] in ["add_role", "mult_xp", "mult_money"]:
                role_button = discord.ui.Button(label="Rôle", style=discord.ButtonStyle.blurple)
                role_button.callback = self.change_role_selection
                self.components.append(role_button)

                time_button = discord.ui.Button(label="Durée", style=discord.ButtonStyle.blurple)
                time_button.callback = self.change_time_modal
                self.components.append(time_button)

                if self.item["use"]["type"] in ["mult_xp", "mult_money"]:
                    mult_button = discord.ui.Button(label="Multiplicateur", style=discord.ButtonStyle.blurple)
                    mult_button.callback = self.change_mult_modal
                    self.components.append(mult_button)

            elif self.item["use"]["type"] == "add_xp":
                amount_button = discord.ui.Button(label="Montant", style=discord.ButtonStyle.blurple)
                amount_button.callback = self.change_amount_modal
                self.components.append(amount_button)

            elif self.item["use"]["type"] == "upgrade_nation":
                upgrade_button = discord.ui.Button(label="Type d'amélioration", style=discord.ButtonStyle.blurple)
                upgrade_button.callback = self.change_upgrade_type_selection
                self.components.append(upgrade_button)

            elif self.item["use"]["type"] == "automate":
                automata_button = discord.ui.Button(label="Type d'automata", style=discord.ButtonStyle.blurple)
                automata_button.callback = self.change_automata_type_selection
                self.components.append(automata_button)

                efficiency_button = discord.ui.Button(label="Efficiency", style=discord.ButtonStyle.blurple)
                efficiency_button.callback = self.change_efficiency_modal
                self.components.append(efficiency_button)

            elif self.item["use"]["type"] == "unlock_recipe":
                recipe_button = discord.ui.Button(label="Recette", style=discord.ButtonStyle.blurple)
                recipe_button.callback = self.change_recipe_selection
                self.components.append(recipe_button)

            button = discord.ui.Button(label="Rendre inutilisable", style=discord.ButtonStyle.red)
            button.callback = self.make_non_usable
            self.components.append(button)

        for component in self.components:
            self.add_item(component)

    async def make_usable(self, interaction):
        self.item["usable"] = True
        self.item["use"] = {
            "type": "none",
            "description": "Texte lors de l'utilisation"
        }
        await self.update(interaction)

    async def make_non_usable(self, interaction):
        self.item["usable"] = False
        del self.item["use"]
        await self.update(interaction)

    async def change_use_type(self, interaction):
        previous_use_type = self.item["use"]["type"]
        use_type = self.change_use_type_select.values[0]
        self.item["use"]["type"] = use_type
        if previous_use_type in ["add_role", "mult_xp", "mult_money"]:
            del self.item["use"]["role"]
            del self.item["use"]["time"]
            if previous_use_type in ["mult_xp", "mult_money"]:
                del self.item["use"]["mult"]
        elif previous_use_type == "add_xp":
            del self.item["use"]["amount"]
        elif previous_use_type == "upgrade_nation":
            del self.item["use"]["upgrade_type"]
        elif previous_use_type == "automate":
            del self.item["use"]["automation_type"]
            del self.item["use"]["efficiency"]
        elif previous_use_type == "unlock_recipe":
            del self.item["use"]["recipe"]

        if use_type in ["add_role", "mult_xp", "mult_money"]:
            self.item["use"]["role"] = None
            self.item["use"]["time"] = "0s"
            if use_type in ["mult_xp", "mult_money"]:
                self.item["use"]["mult"] = 1
        elif use_type == "add_xp":
            self.item["use"]["amount"] = 100
        elif use_type == "upgrade_nation":
            self.item["use"]["upgrade_type"] = "bank"
        elif use_type == "automate":
            self.item["use"]["automation_type"] = "factory"
            self.item["use"]["efficiency"] = 1
        elif use_type == "unlock_recipe":
            self.item["use"]["recipe"] = None

        await self.update(interaction)

    async def change_role_selection(self, interaction):
        if not self.ctx.guild.roles:
            await interaction.response.send_message("Votre serveur n'a pas de rôle", ephemeral=True)
        view = RoleSelection(self.ctx, self.change_role)
        await interaction.response.edit_message(view=view, embed=discord.Embed(color=discord.Color.blue(), description="Choisissez un rôle"))

    async def change_role(self, interaction, role_id):
        self.item["use"]["role"] = role_id
        await self.update(interaction)

    async def change_time_modal(self, interaction):
        modal = StringModal("Changer la durée", "Durée", "10min...", "Format : <temps> + s|min|h|d|w (secondes, minutes, heures, jours, semaines). Ex : 30min", self.change_time)
        await interaction.response.send_modal(modal)

    async def change_time(self, interaction, time):
        try:
            test = Cf.parse_duration(time)
        except ValueError:
            await interaction.response.send_message("Cette durée n'est pas valide", ephemeral=True)
            return
        self.item["use"]["time"] = time
        await self.update(interaction)

    async def change_mult_modal(self, interaction):
        modal = StringModal("Changer le multiplicateur", "Multiplicateur", "1.5...", "Utiliser des points et pas des virgules pour les nombres décimaux", self.change_mult)
        await interaction.response.send_modal(modal)

    async def change_mult(self, interaction, mult):
        if "," in mult:
            await interaction.response.send_message("Espèce de poisson-soif, tu vois ton chien le troubadour ? Je le mange comme si c'était un onigiri sur un chat en céramique", ephemeral=True)
            return
        try:
            mult = float(mult)
        except ValueError:
            await interaction.response.send_message("Le multiplicateur n'est pas valide", ephemeral=True)
            return
        self.item["use"]["mult"] = mult
        await self.update(interaction)

    async def change_amount_modal(self, interaction):
        modal = StringModal("Changer le montant", "Montant", "15...", "", self.change_amount)
        await interaction.response.send_modal(modal)

    async def change_amount(self, interaction, amount):
        try:
            amount = int(amount)
        except ValueError:
            await interaction.response.send_message("Le montant n'est pas valide", ephemeral=True)
            return
        self.item["use"]["amount"] = amount
        await self.update(interaction)

    async def change_upgrade_type_selection(self, interaction):
        view = UpgradeTypeSelection(["bank", "warehouse", "factory", "farm", "online_shop"], self.change_upgrade_type)
        await interaction.response.edit_message(view=view, embed=discord.Embed(color=discord.Color.blue(), description="Choisissez un type d'amélioration de nation"))

    async def change_upgrade_type(self, interaction, upgrade_type):
        self.item["use"]["upgrade_type"] = upgrade_type
        await self.update(interaction)

    async def change_automata_type_selection(self, interaction):
        view = UpgradeTypeSelection(["factory", "farm", "online_shop"], self.change_automata_type)
        await interaction.response.edit_message(view=view, embed=discord.Embed(color=discord.Color.blue(), description="Choisissez un type d'automata"))

    async def change_automata_type(self, interaction, automata_type):
        self.item["use"]["automation_type"] = automata_type
        await self.update(interaction)

    async def change_efficiency_modal(self, interaction):
        modal = StringModal("Changer l'efficacité", "Efficacité", "1.5...",
                            "Utiliser des points et pas des virgules pour les nombres décimaux", self.change_efficiency)
        await interaction.repsonse.send_modal(modal)

    async def change_efficiency(self, interaction, efficiency):
        if "," in efficiency:
            await interaction.response.send_message("Espèce de boit-sans-soif, tu vois ton chat le trouvers ? Je le mange comme si c'était un onigiri sur un chien en céramique", ephemeral=True)
            return
        try:
            efficiency = float(efficiency)
        except ValueError:
            await interaction.response.send_message("L'efficacité n'est pas valide", ephemeral=True)
            return
        self.item["use"]["efficiency"] = efficiency
        await self.update(interaction)

    async def change_recipe_selection(self, interaction):
        craft = Cf.get_craft(self.ctx.guild.id)
        if not craft:
            await interaction.response.send_message("Il n'y a pas de recette sur ce serveur, ajoutez-en avec /edit_crafts", ephemeral=True)
            return
        view = RecipeSelection(self.ctx, self.change_recipe)
        await interaction.response.edit_message(view=view, embed=discord.Embed(color=discord.Color.blue(), description="Choisissez une recette"))

    async def change_recipe(self, interaction, recipe_id):
        self.item["use"]["recipe"] = recipe_id
        await self.update(interaction)

    async def change_use_message_modal(self, interaction):
        modal = StringModal("Changer le message d'utilisation", "Message", "Vous avez bien...", None, self.change_use_message)
        await interaction.response.send_modal(modal)

    async def change_use_message(self, interaction, message):
        self.item["use"]["description"] = message
        await self.update(interaction)

    def create_embed(self):
        embed = discord.Embed(
            color=discord.Color.blue(),
            title="Objets du serveur",
            description=""
        )
        item_descr = ""
        if self.item["buyable"]:
            item_descr += f"> Prix : {self.item["price"]}\n"
        if self.item["sellable"]:
            item_descr += f"> Prix de vente : {self.item["sell_price"]}\n"
        if self.item["usable"]:
            item_descr += f"> Objet utilisable :\n"
            item_descr += f"> Type : **{translate_use_type(self.item["use"]["type"])}**\n"
            item_descr += f"> Message : *{self.item["use"]["description"]}*\n"
            if self.item["use"]["type"] in ["add_role", "mult_xp", "mult_money"]:
                item_descr += f"> Rôle : <@&{self.item["use"]["role"]}>\n"
                item_descr += f"> Durée : **{self.item["use"]["time"]}**\n"
                if self.item["use"]["type"] in ["mult_xp", "mult_money"]:
                    item_descr += f"> Multiplicateur : **{self.item["use"]["mult"]}**\n"
            elif self.item["use"]["type"] == "add_xp":
                item_descr += f"> XP : **{self.item["use"]["amount"]}**\n"
            elif self.item["use"]["type"] == "upgrade_nation":
                item_descr += f"> Type d'amélioration : **{self.item["use"]["upgrade_type"]}**\n"
            elif self.item["use"]["type"] == "automate":
                item_descr += f"> Type d'automata : **{translation_upgrade_type(self.item["use"]["automation_type"])}**\n"
                item_descr += f"> Efficacité : **{self.item["use"]["efficiency"]}**\n"
            elif self.item["use"]["type"] == "unlock_recipe":
                craft = Cf.get_craft(self.ctx.guild.id)
                shop = Cf.get_shop(self.ctx.guild.id)
                item_descr += f"> Recette : {get_recipe_str(self.item["use"]["recipe"], shop, craft)}\n"

        embed.description += f"""
- **{self.item["emoji"]} {self.item["name"]}**
*{self.item["description"]}*
{item_descr}
"""
        return embed

    @discord.ui.button(label="Valider", style=discord.ButtonStyle.green)
    async def validate(self, interaction, button):
        await self.callback_func(interaction)

class ItemEdition(discord.ui.View):
    def __init__(self, ctx, callback_func, item_id):
        super().__init__()
        self.ctx = ctx
        self.callback_func = callback_func
        self.item_id = item_id
        shop = Cf.get_shop(self.ctx.guild.id)
        if not self.item_id:
            last_id = 0
            for item in shop:
                if int(item) > last_id:
                    last_id = int(item)
            self.item_id = str(last_id + 1)
            self.item = {
                "name": "Objet",
                "emoji": "🌀",
                "description": "Description",
                "buyable": False,
                "sellable": False,
                "usable": False
            }
        else:
            self.item = shop[self.item_id]


    async def update(self, interaction):
        await interaction.response.edit_message(view=self, embed=self.create_embed())

    def create_embed(self):
        embed = discord.Embed(
            color=discord.Color.blue(),
            title="Objets du serveur",
            description=""
        )
        item_descr = ""
        if self.item["buyable"]:
            item_descr += f"> Prix : {self.item["price"]}\n"
        if self.item["sellable"]:
            item_descr += f"> Prix de vente : {self.item["sell_price"]}\n"
        if self.item["usable"]:
            item_descr += f"> Objet utilisable :\n"
            item_descr += f"> Type : **{translate_use_type(self.item["use"]["type"])}**\n"
            item_descr += f"> Message : *{self.item["use"]["description"]}*\n"
            if self.item["use"]["type"] in ["add_role", "mult_xp", "mult_money"]:
                item_descr += f"> Rôle : <@&{self.item["use"]["role"]}>\n"
                item_descr += f"> Durée : **{self.item["use"]["time"]}**\n"
            if self.item["use"]["type"] in ["mult_xp", "mult_money"]:
                item_descr += f"> Multiplicateur : **{self.item["use"]["mult"]}**\n"
            if self.item["use"]["type"] == "add_xp":
                item_descr += f"> XP : **{self.item["use"]["amount"]}**\n"
            if self.item["use"]["type"] == "upgrade_nation":
                item_descr += f"> Type d'amélioration : **{self.item["use"]["upgrade_type"]}**\n"
            if self.item["use"]["type"] == "automate":
                item_descr += f"> Type d'automata : **{translation_upgrade_type(self.item["use"]["automation_type"])}**\n"
                item_descr += f"> Efficacité : **{self.item["use"]["efficiency"]}**\n"

        embed.description += f"""
- **{self.item["emoji"]} {self.item["name"]}**
*{self.item["description"]}*
{item_descr}
"""
        return embed

    async def change_name(self, interaction, name):
        if len(name) > 50:
            await interaction.response.send_message("La limite de charactères est de 50", ephemeral=True)
            return
        self.item["name"] = name
        await self.update(interaction)

    async def change_emoji(self, interaction, emoji):
        if not is_emoji(emoji):
            await interaction.response.send_message("Ceci n'est pas un émoji valide", ephemeral=True)
            return
        self.item["emoji"] = emoji
        await self.update(interaction)

    async def change_price(self, interaction, price):
        try:
            if int(price) == 0:
                self.item["buyable"] = False
                del self.item["price"]
            else:
                if int(price) < 0:
                    await interaction.response.send_message("Bien que cela peut être extrêmement drôle, vous ne pouvez pas donner de l'argent gratuit en même temps qu'un item gratuit dans le shop", ephemeral=True)
                    return
                self.item["buyable"] = True
                self.item["price"] = int(price)
        except ValueError:
            await interaction.response.send_message("Ceci n'est pas un montant valide", ephemeral=True)
            return
        await self.update(interaction)

    async def change_sell_price(self, interaction, sell_price):
        try:
            if int(sell_price) == 0:
                self.item["sellable"] = False
                del self.item["sell_price"]
            else:
                if int(sell_price) < 0:
                    await interaction.response.send_message("Bien que cela peut être extrêmement drôle, vous ne pouvez pas prendre de l'argent en même temps que l'objet quand celui-ci est vendu.", ephemeral=True)
                    return
                self.item["sellable"] = True
                self.item["sell_price"] = int(sell_price)
        except ValueError:
            await interaction.response.send_message("Ceci n'est pas un montant valide", ephemeral=True)
            return
        await self.update(interaction)

    @discord.ui.button(label="Changer le nom", style=discord.ButtonStyle.green)
    async def change_name_button(self, interaction, button):
        modal = StringModal("Changer le nom", "Nom", "Vodka...", "", self.change_name)
        await interaction.response.send_modal(modal)

    @discord.ui.button(label="Changer l'émoji", style=discord.ButtonStyle.green)
    async def change_emoji_button(self, interaction, button):
        modal = StringModal("Changer l'émoji", "Émoji", "🌀", "Émojis custom autorisés, mais déconseillés", self.change_emoji)
        await interaction.response.send_modal(modal)

    @discord.ui.button(label="Changer le prix", style=discord.ButtonStyle.green)
    async def change_price_button(self, interaction, button):
        modal = StringModal("Changer le prix", "Prix", "300...", "Pour rendre l'objet inachetable, mettre 0 ici", self.change_price)
        await interaction.response.send_modal(modal)

    @discord.ui.button(label="Changer le prix de vente", style=discord.ButtonStyle.green)
    async def change_sell_price_button(self, interaction, button):
        modal = StringModal("Changer le prix de vente", "Prix de vente", "100...", "Pour rendre l'objet invendable, mettre 0 ici", self.change_sell_price)
        await interaction.response.send_modal(modal)

    @discord.ui.button(label="Utilisation", style=discord.ButtonStyle.green)
    async def use_button(self, interaction, button):
        view = ItemEditionUse(self.ctx, self.item, self.update)
        embed = view.create_embed()
        await interaction.response.edit_message(embed=embed, view=view)

    @discord.ui.button(label="Sauvegarder", style=discord.ButtonStyle.blurple)
    async def save_button(self, interaction, button):
        shop = Cf.get_shop(self.ctx.guild.id)
        shop[self.item_id] = self.item
        Cf.set_shop(self.ctx.guild.id, shop)
        await self.callback_func(interaction)

    @discord.ui.button(label="Abandonner", style=discord.ButtonStyle.red)
    async def discard_button(self, interaction, button):
        await self.callback_func(interaction)

class ItemPanel(discord.ui.View):
    def __init__(self, ctx):
        super().__init__()
        self.ctx = ctx
        self.shop = Cf.get_shop(self.ctx.guild.id)
        self.page = 0
        self.max_pages = max(1, (len(self.shop) + 9) // 10)

        if len(self.shop) > 0:
            self.edit_select = ItemSelect([(item_id, item) for item_id, item in self.shop.items()], self.page, 10, self.edit_item, "Modifier un objet")
            self.add_item(self.edit_select)
            self.delete_select = ItemSelect([(item_id, item) for item_id, item in self.shop.items()], self.page, 10,self.delete_item, "Supprimer un objet")
            self.add_item(self.delete_select)
        else:
            self.edit_select = None
            self.delete_select = None

    async def update(self, interaction):
        self.shop = Cf.get_shop(self.ctx.guild.id)
        self.update_buttons()
        self.update_select()
        await interaction.response.edit_message(view=self, embed=self.create_embed())

    def update_buttons(self):
        self.previous.disabled = self.page == 0
        self.next.disabled = self.page >= self.max_pages - 1

    def update_select(self):
        if len(self.shop) > 0:
            if self.edit_select:
                self.remove_item(self.edit_select)
            self.edit_select = ItemSelect([(item_id, item) for item_id, item in self.shop.items()], self.page, 10, self.edit_item, "Modifier un objet")
            self.add_item(self.edit_select)
            if self.delete_select:
                self.remove_item(self.delete_select)
            self.delete_select = ItemSelect([(item_id, item) for item_id, item in self.shop.items()], self.page, 10,self.delete_item, "Supprimer un objet")
            self.add_item(self.delete_select)
        else:
            if self.edit_select:
                self.remove_item(self.edit_select)
            self.edit_select = None
            if self.delete_select:
                self.remove_item(self.delete_select)
            self.delete_select = None

    def create_embed(self):
        embed = discord.Embed(
            color=discord.Color.blue(),
            title="Objets du serveur",
            description=""
        )
        start = self.page * 10
        end = start + 10
        for item_id, item in list(self.shop.items())[start:end]:
            item_descr = ""
            if item["buyable"]:
                item_descr += f"> Prix : {item["price"]}\n"
            if item["sellable"]:
                item_descr += f"> Prix de vente : {item["sell_price"]}\n"
            if item["usable"]:
                item_descr += f"> Objet utilisable :\n"
                item_descr += f"> Type : **{translate_use_type(item["use"]["type"])}**\n"
                item_descr += f"> Message : *{item["use"]["description"]}*\n"
                if item["use"]["type"] in ["add_role", "mult_xp", "mult_money"]:
                    item_descr += f"> Rôle : <@&{item["use"]["role"]}>\n"
                    item_descr += f"> Durée : **{item["use"]["time"]}**\n"
                if item["use"]["type"] in ["mult_xp", "mult_money"]:
                    item_descr += f"> Multiplicateur : **{item["use"]["mult"]}**\n"
                if item["use"]["type"] == "add_xp":
                    item_descr += f"> XP : **{item["use"]["amount"]}**\n"
                if item["use"]["type"] == "upgrade_nation":
                    item_descr += f"> Type d'amélioration : **{item["use"]["upgrade_type"]}**\n"
                if item["use"]["type"] == "automate":
                    item_descr += f"> Type d'automata : **{translation_upgrade_type(item["use"]["automation_type"])}**\n"
                    item_descr += f"> Efficacité : **{item["use"]["efficiency"]}**\n"

            embed.description += f"""
- **{item["emoji"]} {item["name"]}**
*{item["description"]}*
{item_descr}
"""
        embed.set_footer(text=f"Page {self.page+1}/{self.max_pages} • {len(self.shop)} objets")
        return embed

    @discord.ui.button(label="Précédent", style=discord.ButtonStyle.grey)
    async def previous(self, interaction, button):
        self.page -= 1
        await self.update(interaction)

    @discord.ui.button(label="Suivant", style=discord.ButtonStyle.grey)
    async def next(self, interaction, button):
        self.page += 1
        await self.update(interaction)

    @discord.ui.button(label="Ajouter un objet", style=discord.ButtonStyle.green)
    async def add_item_button(self, interaction, button):
        view = ItemEdition(self.ctx, self.update, None)
        embed = view.create_embed()
        await interaction.response.edit_message(embed=embed, view=view)

    async def edit_item(self, interaction, item_id):
        view = ItemEdition(self.ctx, self.update, item_id)
        embed = view.create_embed()
        await interaction.response.edit_message(embed=embed, view=view)

    async def delete_item(self, interaction, item_id):
        self.shop = Cf.get_shop(self.ctx.guild.id)
        del self.shop[item_id]
        Cf.set_shop(self.ctx.guild.id, self.shop)

        await self.update(interaction)

        craft = Cf.get_craft(self.ctx.guild.id)
        deleted_recipes = []
        for recipe_id, recipe in craft.items():
            if item_id in recipe["input"] or item_id in recipe["output"]:
                deleted_recipes.append(recipe_id)
                del craft[recipe_id]
        Cf.set_craft(self.ctx.guild.id, craft)

        for id, item in self.shop.items():
            if item["usable"]:
                if item["use"]["type"] == "unlock_recipe":
                    if item["use"]["recipe"] in deleted_recipes:
                        del self.shop[id]
                        Cf.set_shop(self.ctx, self.shop)

        gather = Cf.get_gather(self.ctx.guild.id)
        deleted_places = []
        for place_id, place in gather.items():
            if item_id in place["ressources"]:
                del place["ressources"][place_id]
                if not place["ressources"]:
                    deleted_places.append(place_id)
                    del gather[place_id]
        Cf.set_gather(self.ctx.guild.id, gather)

        for user_id in os.listdir(f"files/{self.ctx.guild.id}/"):
            user_id = user_id.removesuffix(".json")
            user_data = Cf.get_user_data(user_id, self.ctx.guild.id)
            if item_id in user_data["items"]:
                del user_data["items"][item_id]
            for recipe_id in deleted_recipes:
                if recipe_id in user_data["unlocked_recipes"]:
                    user_data["unlocked_recipes"].remove(recipe_id)
                if recipe_id in user_data["crafting"]:
                    del user_data["crafting"][recipe_id]
            for place_id in deleted_places:
                if place_id == user_data["gathering"]:
                    user_data["gathering"] = None
                    user_data["finished_gathering"] = None

        nations = Cf.get_nations(self.ctx.guild.id)
        for nation_id, nation in nations.items():
            if item_id in nation["items"]:
                del nation["items"][item_id]
            for location_id, location in nation["automation"]["factory"].items():
                for recipe_id in deleted_recipes:
                    if recipe_id == location["craft"]:
                        location["craft"] = None
                        if location["state"] == "working":
                            location["state"] = "ready"
            for location_id, location in nation["automation"]["farm"].items():
                for place_id in deleted_places:
                    if place_id == location["place"]:
                        location["place"] = None
                        if location["state"] == "working":
                            location["state"] = "ready"
            for location_id, location in nation["automation"]["online_shop"].items():
                if location["item"] == "item_id":
                    location["item"] = None
        Cf.set_nations(self.ctx.guild.id, nations)


class Shop(commands.Cog):
    """
    Permet d'acheter et d'utiliser des items donnant des effets sur l'XP et l'argent ou des permissions
    """
    def __init__(self, bot):
        self.bot = bot

    @guild_only
    @commands.hybrid_command(name="shop")
    async def shop(self, ctx: commands.Context):
        """
        Affiche le shop, où l'on peut acheter toutes sortes d'objets...
        :param ctx:
        :return:
        """
        config = Cf.get_config(ctx.guild.id)
        if not config["enable_xp"]:
            await ctx.send(embed=discord.Embed(color=discord.Color.red(),
                                               description=f"Désolé, mais l'économie n'est pas activée sur ce serveur !"),
                           ephemeral=True)
            return

        if not config["enable_shop"]:
            await ctx.send(embed=discord.Embed(color=discord.Color.red(),
                                               description=f"Désolé, mais le shop n'est pas activée sur ce serveur !"),
                           ephemeral=True)
            return

        shop = Cf.get_shop(ctx.guild.id)
        empty = True
        for item in shop.values():
            if item["buyable"]:
                empty = False
                break
        if empty:
            embed = discord.Embed(color=discord.Color.red(), description=f"Désolé, mais il n'y a rien à vendre ici !")
            await ctx.send(embed=embed)
            return
        buyable_items = [
            (item_id, item)
            for item_id, item in shop.items()
            if item["buyable"]
        ]
        view = ShopPurchaseView(buyable_items)
        embed = discord.Embed(
            title="🛒 SHOP",
            description="Bienvenue au Shop.\nSélectionne un objet ci-dessous.",
            color=discord.Color.gold()
        )
        await ctx.send(
            embed=embed,
            view=view,
            ephemeral=True
        )

    @guild_only
    @commands.hybrid_command(name="sell")
    async def sell(self, ctx: commands.Context):
        """
        Permet de vendre des objets
        :param ctx:
        :return:
        """
        config = Cf.get_config(ctx.guild.id)
        if not config["enable_xp"]:
            await ctx.send(embed=discord.Embed(color=discord.Color.red(),
                                               description=f"Désolé, mais l'économie n'est pas activée sur ce serveur !"),
                           ephemeral=True)
            return

        if not config["enable_shop"]:
            await ctx.send(embed=discord.Embed(color=discord.Color.red(),
                                               description=f"Désolé, mais le shop n'est pas activée sur ce serveur !"),
                           ephemeral=True)
            return

        user_data = Cf.get_user_data(ctx.author.id, ctx.guild.id)
        shop = Cf.get_shop(ctx.guild.id)
        allow = False
        for item_id in user_data["items"]:
            item = shop[item_id]
            if item["sellable"]:
                allow = True
                break
        if not allow:
            await ctx.send(embed=discord.Embed(color=discord.Color.red(), description="Vous n'avez rien à vendre"), ephemeral=True)
            return

        items = [(item_id, item) for item_id, item in shop.items() if item["sellable"] and item_id in user_data["items"]]
        view = ShopPurchaseView(items, "sell")
        embed = discord.Embed(color=discord.Color.gold(), title="Vendre des objets", description=f"Choisis un objet à vendre")
        await ctx.send(embed=embed, view=view, ephemeral=True)

    @guild_only
    @commands.hybrid_command(name="edit_items")
    @commands.has_permissions(administrator=True)
    async def edit_items(self, ctx: commands.Context):
        """
        ADMIN SEULEMENT - Permet de gérer les objets du serveur
        :param ctx:
        :return:
        """

        config = Cf.get_config(ctx.guild.id)
        if not config["enable_shop"]:
            await ctx.send(embed=discord.Embed(color=discord.Color.red(),
                                               description=f"Désolé, mais le shop n'est pas activée sur ce serveur !"),
                           ephemeral=True)
            return

        view = ItemPanel(ctx)
        embed = view.create_embed()
        await ctx.send(embed=embed, view=view, ephemeral=True)

async def setup(bot):
    await bot.add_cog(Shop(bot))