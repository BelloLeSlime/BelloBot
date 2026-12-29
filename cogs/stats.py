import os
import discord
from discord.app_commands import guild_only
from discord.ext import commands
from discord import app_commands
import bot_package.custom_func as Cf
from bot_package.data import flamcoin_symbol, automatic_message
from datetime import datetime, UTC, timedelta
import re


def parse_duration(duration: str) -> datetime:
    match = re.fullmatch(r"(\d+)(min|h|d|w)", duration.lower())
    if match is None:
        raise ValueError("Durée invalide")

    amount = int(match.group(1))
    unit = match.group(2)

    now = datetime.now(UTC)

    if unit == "min":
        return now + timedelta(minutes=amount)
    elif unit == "h":
        return now + timedelta(hours=amount)
    elif unit == "d":
        return now + timedelta(days=amount)
    elif unit == "w":
        return now + timedelta(weeks=amount)
    return now

class Inventory(discord.ui.View):
    inventory = {}
    def __init__(self, ctx: commands.Context):
        super().__init__()
        self.ctx = ctx
        self.page = 0
        self.refresh_inventory()
        self.max_pages = max(1, (len(self.inventory) + 24) // 25)
        self.update_buttons()
        inv = {}
        shop = Cf.get_shop(self.ctx.guild.id)
        for item_id, amount in self.inventory.items():
            item = shop[item_id]
            if item["usable"]:
                inv[item_id]=amount
        if inv:
            self.select = InventorySelect(self.ctx, inv, self.page, self)
            self.add_item(self.select)
        else:
            self.select = None

    async def update(self, interaction):
        self.refresh_inventory()
        self.max_pages = max(1, (len(self.inventory) + 24) // 25)
        if self.page >= self.max_pages:
            self.page = self.max_pages-1
        self.update_buttons()
        if self.select:
            self.remove_item(self.select)
        inv = {}
        shop = Cf.get_shop(self.ctx.guild.id)
        for item_id, amount in self.inventory.items():
            item = shop[item_id]
            if item["usable"]:
                inv[item_id] = amount
        if inv:
            self.select = InventorySelect(self.ctx, inv, self.page, self)
            self.add_item(self.select)
        else:
            self.select = None
        await interaction.response.edit_message(
            embed=self.create_embed(),
            view=self
        )

    def update_buttons(self):
        self.previous.disabled = self.page == 0
        self.next.disabled = self.page >= self.max_pages - 1

    def refresh_inventory(self):
        self.inventory = Cf.get_user_data(self.ctx.author.id, self.ctx.guild.id)["items"]

    def create_embed(self):
        embed = discord.Embed(color=discord.Color.blue(),title=f"Inventaire de {self.ctx.author.display_name}", description="")
        shop = Cf.get_shop(self.ctx.guild.id)
        start = self.page * 25
        end = start + 25
        for item,amount in list(self.inventory.items())[start:end]:
            name = f"- **{shop[item]["emoji"]} {shop[item]["name"]}** : {amount}"
            description = f"> {shop[item]["description"]}"
            embed.add_field(name=name, value=description, inline=False)
        embed.set_footer(
            text=f"Page {self.page + 1}/{self.max_pages} • {len(self.inventory)} objets différents"
        )
        return embed

    @discord.ui.button(label="Précédent", style=discord.ButtonStyle.secondary)
    async def previous(self, interaction: discord.Interaction, button: discord.ui.Button):
        self.page -= 1
        await self.update(interaction)

    @discord.ui.button(label="Suivant", style=discord.ButtonStyle.secondary)
    async def next(self, interaction: discord.Interaction, button: discord.ui.Button):
        self.page += 1
        await self.update(interaction)

class InventorySelect(discord.ui.Select):
    def __init__(self, ctx, inventory, page, view):
        self.ctx = ctx
        self.inventory = inventory
        self.page = page
        self.ogview = view
        start = self.page * 25
        end = start + 25
        options = []
        shop = Cf.get_shop(self.ctx.guild.id)
        for item in list(self.inventory.keys())[start:end]:
            options.append(discord.SelectOption(label=f"{shop[item]["emoji"]} {shop[item]["name"]}", value=item))

        super().__init__(options=options, placeholder="Utiliser un objet...")

    async def callback(self, interaction: discord.Interaction):
        ctx = self.ctx
        item = self.values[0]
        user = ctx.author
        user_data = Cf.get_user_data(user.id, ctx.guild.id)
        if not item in user_data["items"]:
            await interaction.response.send_message("Vous n'avez plus cet objet. Tu te croyais malin à utiliser ou vendre cet objet avant de l'utiliser encore ?", ephemeral=True)
            return
        shop = Cf.get_shop(ctx.guild.id)

        item_id = item
        item = shop[item]
        type = item["use"]["type"]

        if type == "add_role":
            role_id = item["use"]["role"]
            role = await ctx.guild.fetch_role(role_id)
            await ctx.author.add_roles(role)
            expiration = parse_duration(item["use"]["time"])
            user_data["temp_effects"][item_id] = expiration.isoformat()
        elif type == "mult_xp":
            role_id = item["use"]["role"]
            role = await ctx.guild.fetch_role(role_id)
            await ctx.author.add_roles(role)
            user_data["mult_xp"] = item["use"]["mult"]
            expiration = parse_duration(item["use"]["time"])
            user_data["temp_effects"][item_id] = expiration.isoformat()
        elif type == "mult_money":
            role_id = item["use"]["role"]
            role = await ctx.guild.fetch_role(role_id)
            await ctx.author.add_roles(role)
            user_data["mult_money"] = item["use"]["mult"]
            expiration = parse_duration(item["use"]["time"])
            user_data["temp_effects"][item_id] = expiration.isoformat()
        elif type == "add_xp":
            user_data["xp"] += item["use"]["amount"]
        elif type == "create_nation":
            if user_data["nation"]:
                await interaction.response.send_message("Vous faîtes déjà partie d'une nation, quittez la pour en créer une autre.", ephemeral=True)
                return
            nation = {
                "name": f"Nation de {interaction.user.display_name}",
                "icon_url": "https://slimepunk.fr/img/icon.png",
                "color": 0xff0000,
                "members": [
                    {
                        "id": interaction.user.id,
                        "role": "leader"
                    }
                ],
                "upgrades": {
                    "bank": 0,
                    "warehouse": 0,
                    "factory": 0,
                    "farm": 0,
                    "online_shop": 0
                },
                "money": 0,
                "items": {},
                "automation": {
                    "factory": {},
                    "farm": {},
                    "online_shop": {}
                }
            }
            nations = Cf.get_nations(interaction.guild.id)
            last_id = 0
            for nation_id in nations:
                if int(nation_id) > last_id:
                    last_id = int(nation_id)
            nation_id = str(last_id + 1)
            nations[nation_id] = nation
            user_data["nation"] = nation_id
            Cf.set_nations(interaction.guild.id, nations)
        elif type == "upgrade_nation":
            if not user_data["nation"]:
                await interaction.response.send_message("Vous ne faîtes pas partie d'une nation, rejoignez-en une pour utiliser cet objet", ephemeral=True)
                return

            nation = Cf.get_nation(user_data["nation"], interaction.guild.id)
            for member in nation["members"]:
                if member["id"] == interaction.user.id:
                    role = member["role"]

            if role == "limited":
                await interaction.response.send_message(
                    "Vous êtes un membre limité de votre nation. Vous ne pouvez pas l'améliorer.", ephemeral=True)
                return

            if nation["upgrades"][item["use"]["upgrade_type"]] == 5:
                await interaction.response.send_message(
                    "Cette amélioration est déjà à son maximum", ephemeral=True)
                return

            nation["upgrades"][item["use"]["upgrade_type"]] += 1

            if item["use"]["upgrade_type"] in ["factory", "farm", "online_shop"]:
                nation["automation"][item["use"]["upgrade_type"]][str(nation["upgrades"][item["use"]["upgrade_type"]])] = {}

            Cf.set_nation(user_data["nation"], interaction.guild.id, nation)
        elif type == "automate":
            if not user_data["nation"]:
                await interaction.response.send_message("Vous ne faîtes pas partie d'une nation, rejoignez-en une pour utiliser cet objet", ephemeral=True)
                return

            nation = Cf.get_nation(user_data["nation"], interaction.guild.id)
            for member in nation["members"]:
                if member["id"] == interaction.user.id:
                    role = member["role"]

            if role == "limited":
                await interaction.response.send_message(
                    "Vous êtes un membre limité de votre nation. Vous ne pouvez pas l'améliorer.", ephemeral=True)
                return

            valid_location_id = None
            for location_id, location in nation["automation"][item["use"]["automation_type"]].items():
                if not location:
                    valid_location_id = location_id
                    break

            if not valid_location_id:
                await interaction.response.send_message(
                    "Il n'y a pas d'emplacement libre pour cet automata.", ephemeral=True)
                return

            if item["use"]["automation_type"] == "factory":
                nation["automation"][item["use"]["automation_type"]][valid_location_id] = {
                    "automata": item_id,
                    "craft": None,
                    "crafting": None,
                    "state": "ready"
                }
            elif item["use"]["automation_type"] == "farm":
                nation["automation"][item["use"]["automation_type"]][valid_location_id] = {
                    "automata": item_id,
                    "place": None,
                    "gathering": None,
                    "state": "ready"
                }
            elif item["use"]["automation_type"] == "online_shop":
                nation["automation"][item["use"]["automation_type"]][valid_location_id] = {
                    "automata": item_id,
                    "item": None,
                    "state": "ready"
                }

            Cf.set_nation(user_data["nation"], interaction.guild.id, nation)
        elif type == "unlock_recipe":
            if item["use"]["recipe"] in user_data["unlocked_recipes"]:
                await interaction.response.send_message("Vous avez déjà débloqué cette recette.", ephemeral=True)
                return
            user_data["unlocked_recipes"].append(item["use"]["recipe"])

        if user_data["items"][item_id] == 1:
            del user_data["items"][item_id]
        else:
            user_data["items"][item_id] -= 1
        Cf.set_user_data(user.id, ctx.guild.id, user_data)

        embed = discord.Embed(color=discord.Color.blue(), description=item["use"]["description"])
        await ctx.send(embed=embed, ephemeral=True)
        await self.ogview.update(interaction)

class GiftItemSelection(discord.ui.View):
    def __init__(self, ctx: commands.Context, amount, user):
        super().__init__()
        self.ctx = ctx
        self.amount = amount
        self.user = user
        self.user_data = Cf.get_user_data(ctx.author.id, ctx.guild.id)
        self.shop = Cf.get_shop(ctx.guild.id)
        self.page = 0
        self.max_pages = max(1, (len(self.user_data["items"]) + 24) // 25)
        start = self.page * 25
        end = start + 25
        self.select = discord.ui.Select(options=[
            discord.SelectOption(label=item["name"] + " x " + str(self.user_data["items"][item_id]), value=item_id, emoji=item["emoji"], description=item["description"]) for item_id, item in list(self.shop.items())[start:end] if item_id in self.user_data["items"]
        ],
        placeholder="Choisissez un objet à donner")
        if not self.select.options:
            return
        self.select.callback = self.select_callback
        self.add_item(self.select)

        self.previous.disabled = self.page == 0
        self.next.disabled = self.page == self.max_pages - 1

    async def update(self, interaction):
        await self.update_select(interaction)
        self.previous.disabled = self.page == 0
        self.next.disabled = self.page == self.max_pages - 1
        await interaction.response.edit_message(view=self)

    async def update_select(self, interaction):
        self.user_data = Cf.get_user_data(self.ctx.author.id, self.ctx.guild.id)
        self.shop = Cf.get_shop(self.ctx.guild.id)
        self.page = 0
        self.max_pages = max(1, (len(self.user_data["items"]) + 24) // 25)
        start = self.page * 25
        end = start + 25
        self.remove_item(self.select)
        self.select = discord.ui.Select(options=[
            discord.SelectOption(label=item["name"] + " x " + str(self.user_data["items"][item_id]), value=item_id,
                                 emoji=item["emoji"], description=item["description"]) for item_id, item in
            list(self.shop.items())[start:end] if item_id in self.user_data["items"] and (
                self.user_data["items"][item_id] if item_id in self.user_data["items"] else 0) >= self.amount
        ],
            placeholder="Choisissez un objet à donner")
        if not self.select.options:
            return False
        self.select.callback = self.select_callback
        self.add_item(self.select)
        return True

    async def select_callback(self, interaction):
        item_id = self.select.values[0]
        self.user_data = Cf.get_user_data(self.ctx.author.id, self.ctx.guild.id)
        if not item_id in self.user_data["items"]:
            await interaction.response.send_message("Vous n'avez plus cet objet. Tu te croyais malin à donner un objet juste après l'avoir utilisé ou donné à quelqu'un d'autre ?", ephemeral=True)
            return
        if self.user_data["items"][item_id] < self.amount:
            await interaction.response.send_message(
                "Vous n'avez pas assez de cet objet.",
                ephemeral=True)
            return
        self.user_data["items"][item_id] -= self.amount
        if self.user_data["items"][item_id] == 0:
            del self.user_data["items"][item_id]
        Cf.set_user_data(self.ctx.author.id, self.ctx.guild.id, self.user_data)

        user_data = Cf.get_user_data(self.user.id, self.ctx.guild.id)
        if not item_id in user_data["items"]:
            user_data["items"][item_id] = self.amount
        else:
            user_data["items"][item_id] += self.amount
        Cf.set_user_data(self.user.id, self.ctx.guild.id, user_data)

        item = self.shop[item_id]
        await interaction.response.edit_message(embed=discord.Embed(color=discord.Color.green(), description=f"Vous avez bien donné **{self.amount}** **{item["emoji"]} {item["name"]}** à {self.user.mention}"), view=None)

    @discord.ui.button(label="Précédent", style=discord.ButtonStyle.secondary)
    async def previous(self, interaction, button):
        self.page -= 1
        await self.update(interaction)

    @discord.ui.button(label="Suivant", style=discord.ButtonStyle.secondary)
    async def next(self, interaction, button):
        self.page += 1
        await self.update(interaction)

class Stats(commands.Cog):
    """
    Permet de voir et gérer les statistiques niveau XP et argent
    """
    def __init__(self, bot):
        self.bot = bot

    @guild_only
    @commands.hybrid_command(name="xp")
    async def xp(self, ctx: commands.Context, user: discord.User = None):
        """
        Permet de regarder le nombre d'XP d'utilisateur
        :param ctx: Context
        :param user: Utilisateur
        :return:
        """

        config = Cf.get_config(ctx.guild.id)
        if not config["enable_xp"]:
            await ctx.send(embed=discord.Embed(color=discord.Color.red(),
                                               description=f"Désolé, mais l'économie n'est pas activée sur ce serveur !"),
                           ephemeral=True)
            return

        if user is None:
            user = ctx.author
        user_data_xp = Cf.get_user_data(user.id, ctx.guild.id)
        embed = discord.Embed(color=discord.Color.blue(), title=f"Niveau et XP de {user.display_name}")
        if user == self.bot.user:
            embed.description = f"Je suis au niveau {user_data_xp['level']}, j'ai {user_data_xp['xp']} xp et il me manque {(user_data_xp["level"] ** 2 * 2 + 12) - user_data_xp['xp']} xp pour passer au niveau {user_data_xp['level'] + 1}."
        elif user == ctx.author:
            embed.description = f"Tu es au niveau {user_data_xp['level']}, tu as {user_data_xp['xp']} xp et il te manque {(user_data_xp["level"] ** 2 * 2 + 12) - user_data_xp['xp']} xp pour passer au niveau {user_data_xp['level'] + 1}."
        else:
            embed.description = f"{user.display_name} est au niveau {user_data_xp['level']}, il a {user_data_xp['xp']} xp et il lui manque {(user_data_xp["level"] ** 2 * 2 + 12) - user_data_xp['xp']} xp pour passer au niveau {user_data_xp['level'] + 1}."
        await ctx.send(embed=embed)

    @guild_only
    @commands.hybrid_command(name="wallet")
    async def wallet(self, ctx: commands.Context, user: discord.User = None):
        """
        Permet de regarder le niveau d'argent d'un utilisateur
        :param ctx: Context
        :param user: Utilisateur
        :return:
        """

        config = Cf.get_config(ctx.guild.id)
        if not config["enable_xp"]:
            await ctx.send(embed=discord.Embed(color=discord.Color.red(),
                                               description=f"Désolé, mais l'économie n'est pas activée sur ce serveur !"),
                           ephemeral=True)
            return

        if user is None:
            user = ctx.author
        user_data_xp = Cf.get_user_data(user.id, ctx.guild.id)
        money = user_data_xp["money"]
        embed = discord.Embed(color=discord.Color.green(), title=f"Porte-feuilles de {user.display_name}")
        if user == self.bot.user:
            embed.description = f"J'ai actuellement {money}₣."
        elif user == ctx.author:
            embed.description = f"Tu as actuellement {money}₣."
        else:
            embed.description = f"{user.display_name} a actuellement {money}₣."
        await ctx.send(embed=embed)

    @guild_only
    @commands.hybrid_command(name="inventory")
    async def inventory(self, ctx: commands.Context):
        """
        Affiche l'inventaire d'un utilisateur
        :param ctx: Context
        :param user: Utilisateur
        :return:
        """

        config = Cf.get_config(ctx.guild.id)
        if not config["enable_shop"]:
            await ctx.send(embed=discord.Embed(color=discord.Color.red(),
                                               description=f"Désolé, mais le shop n'est pas activée sur ce serveur !"),
                           ephemeral=True)
            return

        inventory = Cf.get_user_data(ctx.author.id, ctx.guild.id)["items"]
        if not inventory:
            embed = discord.Embed(color=discord.Color.red(),description=f"Votre inventaire est vide.")
            embed.set_image(url="https://t3.ftcdn.net/jpg/06/10/21/78/360_F_610217868_WSchvKbk9BmXheDWDwPgPIFbWvrjpRuL.jpg")
            await ctx.send(embed=embed, ephemeral=True)
            return

        view = Inventory(ctx)
        embed = view.create_embed()
        await ctx.send(embed=embed, view=view, ephemeral=True)

    @guild_only
    @commands.hybrid_command(name="stats")
    async def stats(self, ctx: commands.Context, user: discord.User | None = None):
        """
        Affiche les statistiques d'un utilisateur (XP, argent, effets temporaires)
        :param ctx: Context
        :param user: Utilisateur
        :return:
        """

        config = Cf.get_config(ctx.guild.id)
        if not config["enable_xp"]:
            await ctx.send(embed=discord.Embed(color=discord.Color.red(),
                                               description=f"Désolé, mais l'économie n'est pas activée sur ce serveur !"),
                           ephemeral=True)
            return

        user = ctx.author if user == None else user
        user_data = Cf.get_user_data(user.id, ctx.guild.id)
        level = user_data["level"]
        xp = user_data["xp"]
        money = user_data["money"]
        effects = user_data["temp_effects"].copy()
        shop = Cf.get_shop(ctx.guild.id)

        embed = discord.Embed(title = f"Stats de {user.display_name} :", color = discord.Color.green())
        descr = f"**Niveau** : **{level}**\n"
        descr += f"**XP** : **{xp}**/**{level ** 2 * 2 + 12}** (il manque **{(level ** 2 * 2 + 12) - xp}** pour le prochain niveau)\n"
        descr += f"**Argent** : **{money}₣**\n"
        descr += f"**Effets temporaires** : \n"
        for effect in effects.keys():
            if not effect in shop.keys():
                del user_data["temp_effects"][effect]
                Cf.set_user_data(user.id, ctx.guild.id, user_data)
                continue
            dt = datetime.fromisoformat(effects[effect])
            expires_at = dt.strftime("%d/%m/%Y à %H:%M")
            name = shop[effect]["name"]
            descr += f">  -**{name}** : expire le {expires_at}\n"
        embed.description = descr

        await ctx.send(embed=embed)

    async def gift_what_autocomplete(self, interaction: discord.Interaction, current: str):
        return [
            app_commands.Choice(name="xp", value="xp"),
            app_commands.Choice(name="money", value="money"),
            app_commands.Choice(name="item", value="item"),
        ]

    @guild_only
    @commands.hybrid_command(name="gift")
    @app_commands.autocomplete(what=gift_what_autocomplete)
    async def gift(self, ctx: commands.Context, user: discord.User, what: str, amount: int):
        """
        Permet de donner de l'XP, de l'argent ou des objets à un autre utilisateur
        :param ctx: Context
        :param user: Utilisateur qui reçoit le cadeau
        :param what: XP ou argent
        :param amount: Combien d'XP ou d'argent donner ?
        :return:
        """

        config = Cf.get_config(ctx.guild.id)
        if not config["enable_xp"]:
            await ctx.send(embed=discord.Embed(color=discord.Color.red(),
                                               description=f"Désolé, mais l'économie n'est pas activée sur ce serveur !"),
                           ephemeral=True)
            return
        if not config["enable_shop"] and what == "item":
            await ctx.send(embed=discord.Embed(color=discord.Color.red(),
                                               description=f"Désolé, mais les objets ne sont pas activés sur ce serveur !"),
                           ephemeral=True)
            return

        if user == ctx.author:
            await ctx.send(embed=discord.Embed(color=discord.Color.red(),description="Vous ne pouvez pas donner à vous-même"), ephemeral=True)
            return

        if what == "item":
            user_data = Cf.get_user_data(ctx.author.id, ctx.guild.id)
            if not user_data["items"]:
                await ctx.send("Vous n'avez rien à donner", ephemeral=True)
                return
            view = GiftItemSelection(ctx, amount, user)
            embed = discord.Embed(color=discord.Color.green(), description=f"Choisissez {amount} objet à donner à {user.mention}")
            await ctx.send(embed=embed, view=view, ephemeral=True)
            return

        if not what in ["xp", "money"]:
            await ctx.send(embed=discord.Embed(color=discord.Color.red(),description="Vous ne pouvez transférer que de l'argent, de l'XP et des objets"), ephemeral=True)
            return

        if amount < 0:
            embed = discord.Embed(color=discord.Color.red(), description=f"Bien tenté, mais vous ne pouvez pas voler {user.display_name} !")
            await ctx.send(embed=embed)
            return

        user_1 = ctx.author
        user_2 = user

        user_1_data = Cf.get_user_data(user_1.id, ctx.guild.id)
        if user_1_data[what] < amount:
            embed = discord.Embed(color=discord.Color.red(), description=f"Vous n'avez pas assez d'{"XP" if what == "xp" else "argent"} à donner :/")
            await ctx.send(embed=embed)
        else:
            user_2_data = Cf.get_user_data(user_2.id, ctx.guild.id)
            user_1_data[what] -= amount
            user_2_data[what] += amount
            Cf.set_user_data(user_1.id, ctx.guild.id, user_1_data)
            Cf.set_user_data(user_2.id, ctx.guild.id, user_2_data)

            embed = discord.Embed(color=discord.Color.green(), description=f"Vous avez bien envoyé {amount}{"XP" if what == "xp" else flamcoin_symbol} à {user_2.display_name} !")
            await ctx.send(embed=embed)

    @guild_only
    @commands.hybrid_command(name="top")
    @app_commands.autocomplete(what=gift_what_autocomplete)
    async def top(self, ctx: commands.Context, what: str, user: discord.User = None):
        """
        Affiche les 10 premiers du classement de l'XP ou de l'argent, ainsi que votre propre classement
        :param ctx:
        :param what: XP ou argent
        :param user: Utilisateur à connaître le rang
        :return:
        """

        config = Cf.get_config(ctx.guild.id)
        if not config["enable_xp"]:
            await ctx.send(embed=discord.Embed(color=discord.Color.red(),
                                               description=f"Désolé, mais l'économie n'est pas activée sur ce serveur !"),
                           ephemeral=True)
            return

        await ctx.defer()

        if user is None:
            user = ctx.author

        if what == "xp":
            level_top = {}
            for file in os.listdir(f"./files/user_info/{ctx.guild.id}"):
                user_id = file.split(".")[0]
                user_data = Cf.get_user_data(user_id, ctx.guild.id)
                level = user_data["level"]
                level_top[user_id] = level
            level_top = dict(sorted(level_top.items(), key=lambda item: item[1], reverse=True))
            embed = discord.Embed(color=discord.Color.green(), title="TOP du serveur", description="")
            for i, user_id in enumerate(level_top):
                level = level_top[user_id]
                if i >= 10:
                    break
                embed.description += f"#{i + 1} <@{user_id}> : Niveau {level}\n"
            for i, user_id in enumerate(level_top):
                level = level_top[user_id]
                if user_id == str(user.id):
                    embed.description += f"\n{"Vous êtes " if ctx.author == user else f"<@{user_id}> est "}#{i + 1} avec {level} niveaux"

        else:
            money_top = {}
            for file in os.listdir(f"./files/user_info/{ctx.guild.id}"):
                user_id = file.split(".")[0]
                user_data = Cf.get_user_data(user_id, ctx.guild.id)
                money = user_data["money"]
                money_top[user_id] = money
            money_top = dict(sorted(money_top.items(), key=lambda item: item[1], reverse=True))
            embed = discord.Embed(color=discord.Color.green(), title="TOP du serveur", description="")
            for i, user_id in enumerate(money_top):
                money = money_top[user_id]
                if i >= 10:
                    break
                embed.description += f"#{i+1} <@{user_id}> : {money}{flamcoin_symbol}\n"
            for i, user_id in enumerate(money_top):
                money = money_top[user_id]
                if user_id == str(user.id):
                    embed.description += f"\n{"Vous êtes " if ctx.author == user else f"<@{user_id}> est "}#{i+1} avec {money}{flamcoin_symbol}"

        await ctx.send(embed=embed)


async def setup(bot):
    await bot.add_cog(Stats(bot))
