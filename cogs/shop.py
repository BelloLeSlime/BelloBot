import discord
import os
from discord._types import ClientT
from discord.app_commands import guild_only
from discord.ext import commands
import bot_package.custom_func as Cf
from discord import app_commands, Interaction
from bot_package.data import flamcoin_symbol, automatic_message
import re
from datetime import datetime, timedelta, UTC
from random import randint

class ShopSelect(discord.ui.Select):
    def __init__(self, items, page=0, action="buy"):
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
                                      description="Revenez plus tard ! Utilisez votre nouvel objet avec /inventory !")
                await interaction.response.send_message(embed=embed, ephemeral=True)
            else:
                embed = discord.Embed(color=discord.Color.red(), title="Vous n'avez pas assez d'argent pour acheter ça",
                                      description=f"Cet objet coûte {price}{flamcoin_symbol} mais vous n'en avez que {wallet}.")
                await interaction.response.send_message(embed=embed, ephemeral=True)
                buyable_items = [
                    (item_id, item)
                    for item_id, item in Cf.get_shop(interaction.guild_id).items()
                    if item["buyable"]
                ]
                await interaction.edit_original_response(view=ShopPurchaseView(buyable_items))
        elif self.action=="delete":
            item = self.values[0]
            shop = Cf.get_shop(interaction.guild_id)
            del shop[item]
            Cf.set_shop(interaction.guild_id, shop)

            craft = Cf.get_craft(interaction.guild.id)
            for recipe_id, recipe in craft.items():
                if item in recipe["input"] or item in recipe["output"]:
                    del craft[recipe_id]
            Cf.set_craft(interaction.guild.id, craft)

            gather = Cf.get_gather(interaction.guild.id)
            for place_id, place in gather.items():
                if item in place["ressources"]:
                    del place["ressources"][item]
                    if not place["ressources"]:
                        del gather[place_id]
            Cf.set_gather(interaction.guild.id, gather)

            for user_id in os.listdir(f"files/user_info/{interaction.guild_id}/"):
                user_id = user_id.removesuffix(".json")
                user_data = Cf.get_user_data(user_id, interaction.guild_id)
                if item in user_data["items"]:
                    del user_data["items"][item]
                for recipe_id in user_data["unlocked_recipes"]:
                    if not recipe_id in craft:
                        user_data["unlocked_recipes"].remove(recipe_id)
                for recipe_id  in user_data["crafting"]:
                    if not recipe_id in craft:
                        del user_data["crafting"][recipe_id]
                for place_id  in user_data["gathering"]:
                    if not place_id in gather:
                        del user_data["gathering"][place_id]
                Cf.set_user_data(user_id, interaction.guild_id, user_data)

            nations = Cf.get_nations(interaction.guild_id)
            for nation_id, nation in nations.items():
                if item in nation["items"]:
                    del nation["items"][item]
                for location_id, location in nation["automation"]["factory"]:
                    if not location["craft"] in craft:
                        location["craft"] = None
                        if location["state"] == "working":
                            location["state"] = "ready"
                            location["crafting"] = None
                for location_id, location in nation["automation"]["farm"]:
                    if not location["place"] in gather:
                        location["place"] = None
                        if location["state"] == "working":
                            location["state"] = "ready"
                            location["gathering"] = None
                for location_id, location in nation["automation"]["online_shop"]:
                    if location["item"] == item:
                        location["item"] = None
            Cf.set_nations(interaction.guild.id, nations)

            await interaction.response.send_message(f"L'item a bien été supprimé", ephemeral=True)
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
            await interaction.response.send_message(embed=embed, ephemeral=True)
            user_data = Cf.get_user_data(interaction.user.id, interaction.guild_id)
            shop = Cf.get_shop(interaction.guild_id)
            allow = False
            for item_id in user_data["items"]:
                item = shop[item_id]
                if item["sellable"]:
                    allow = True
                    break
            if not allow:
                await interaction.edit_original_response(embed=discord.Embed(color=discord.Color.red(), description="Vous n'avez rien à vendre"),view=None)
                return

            items = [(item_id, item) for item_id, item in shop.items() if
                     item["sellable"] and item_id in user_data["items"]]
            view = ShopPurchaseView(items, "sell")
            await interaction.edit_original_response(view=view)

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

class ItemsView(discord.ui.View):
    def __init__(self, ctx, shop):
        super().__init__(timeout=180)
        self.ctx = ctx
        self.shop = list(shop.items())
        self.page = 0
        self.max_pages = max(1, (len(self.shop) + 4) // 5)

        self.update_buttons()

    def update_buttons(self):
        self.previous.disabled = self.page == 0
        self.next.disabled = self.page >= self.max_pages - 1

    def create_embed(self):
        embed = discord.Embed(
            color=discord.Color.green(),
            title="Objets achetables au shop"
        )

        start = self.page * 5
        end = start + 5

        for item_id, item in self.shop[start:end]:
            embed.description = (embed.description or "") + (
                f"\n- Objet {item_id} : **{item['emoji']} {item['name']}**\n"
                f"> *{item['description']}*\n"
            )

            if item["buyable"]:
                embed.description += (
                    f"> Prix : {item['price']}{flamcoin_symbol}\n"
                )

            if item["sellable"]:
                embed.description += (
                    f"> Prix de vente : {item["sell_price"]}{flamcoin_symbol}\n"
                )

            if item["usable"]:
                use = item["use"]

                embed.description += (
                    f"> Utilisation :\n"
                    f"> Type : {use['type']}\n"
                    f"> Description : {use['description']}\n"
                )

                if use.get("role"):
                    role = self.ctx.guild.get_role(int(use["role"]))
                    role_name = role.mention if role else use["role"]
                    embed.description += f"> Rôle : {role_name}\n"

                if use.get("time"):
                    embed.description += f"> Temps : {use['time']}\n"

                if use.get("amount"):
                    embed.description += f"> Nombre : {use['amount']}\n"

                if use.get("mult"):
                    embed.description += f"> Multiplicateur : {use['mult']}\n"

        embed.set_footer(
            text=f"Page {self.page + 1}/{self.max_pages} • {len(self.shop)} objets"
        )

        return embed

    @discord.ui.button(label="Précédent", style=discord.ButtonStyle.secondary)
    async def previous(self, interaction: discord.Interaction, button: discord.ui.Button):
        self.page -= 1
        self.update_buttons()

        await interaction.response.edit_message(
            embed=self.create_embed(),
            view=self
        )

    @discord.ui.button(label="Suivant", style=discord.ButtonStyle.secondary)
    async def next(self, interaction: discord.Interaction, button: discord.ui.Button):
        self.page += 1
        self.update_buttons()

        await interaction.response.edit_message(
            embed=self.create_embed(),
            view=self
        )

class ItemCreation1(discord.ui.Modal, title="Création d'un objet"):
    def __init__(self):
        super().__init__()
        placeholder = randint(0, 4)
        self.name = discord.ui.TextInput(placeholder=["Vodka","Raspberry Pi","Orange","Saumon","Rôle couleur caca"][placeholder])
        self.emoji = discord.ui.TextInput(placeholder=["🍺","🔋","🍊","🐟","💩"][placeholder])
        self.description = discord.ui.TextInput(placeholder=["De la bonne vodka communiste","Attention à ne pas le faire crâmer","orange","saumon saumon","Un rôle pour avoir une couleur ma foa tré belle sur son pseudo"][placeholder], style=discord.TextStyle.paragraph)
        self.buyable = discord.ui.Checkbox()
        self.usable = discord.ui.Checkbox()
        self.add_item(discord.ui.Label(
            text="Nom",
            component=self.name
        ))
        self.add_item(discord.ui.Label(
            text="Emoji",
            component=self.emoji
        ))
        self.add_item(discord.ui.Label(
            text="Description",
            component=self.description
        ))
        self.add_item(discord.ui.Label(
            text="Buyable",
            component=self.buyable
        ))
        self.add_item(discord.ui.Label(
            text="Usable",
            component=self.usable
        ))

    async def on_submit(self, interaction: Interaction[ClientT], /) -> None:
        item = {
            "name": self.name.value,
            "description": self.description.value,
            "emoji": self.emoji.value,
            "buyable": self.buyable.value,
            "price": None,
            "usable": self.usable.value,
            "use": {
                "type": None,
                "description": None,
            }
        }
        await interaction.response.send_message(
            "Informations générales enregistrées.",
            view=ContinueView(lambda: ItemCreation2(item)),
            ephemeral=True
        )
        return

class ItemCreation2(discord.ui.Modal, title="Création d'un objet"):
    def __init__(self, item):
        super().__init__()
        self.item = item
        self.sellable = discord.ui.Checkbox()
        self.add_item(discord.ui.Label(
            text="Vendable",
            component=self.sellable
        ))
        if self.item["buyable"]:
            self.price = discord.ui.TextInput(placeholder="500...")
            self.add_item(discord.ui.Label(
                text="Prix",
                component=self.price
            ))
        if self.item["usable"]:
            self.type = discord.ui.Select(options=[
                discord.SelectOption(label="Ajouter un rôle", value="add_role"),
                discord.SelectOption(label="Multiplier l'XP", value="mult_xp"),
                discord.SelectOption(label="Multiplier l'argent", value="mult_money"),
                discord.SelectOption(label="Ajouter de l'XP", value="add_xp"),
                discord.SelectOption(label="Créer une nation", value="create_nation"),
                discord.SelectOption(label="Améliorer une nation", value="upgrade_nation"),
                discord.SelectOption(label="Automatisation (dans une nation)", value="automate"),
                discord.SelectOption(label="Rien (seulement un texte)", value="none")
            ])
            self.add_item(discord.ui.Label(
                text="Utilisation de l'objet",
                component=self.type
            ))

    async def on_submit(self, interaction: Interaction[ClientT], /) -> None:
        if self.item["buyable"]:
            try:
                self.item["price"] = int(self.price.value)
            except ValueError:
                await interaction.response.send_message(
                    "Prix invalide",
                    view=ContinueView(
                        lambda: ItemCreation2(self.item)
                    ),
                    ephemeral=True
                )
                return
        self.item["sellable"] = self.sellable.value
        if self.item["usable"]:
            self.item["use"]["type"] = self.type.values[0]
            await interaction.response.send_message(
                "Informations complémentaires enregistrées.",
                view=ContinueView(
                    lambda: ItemCreation3(self.item, interaction)
                ),
                ephemeral=True
            )
            return
        if self.item["sellable"]:
            await interaction.response.send_message(
                "Informations complémentaires enregistrées.",
                view=ContinueView(
                    lambda: ItemCreation3(self.item, interaction)
                ),
                ephemeral=True
            )
            return
        add_item(self.item, interaction.guild.id)
        await interaction.response.send_message(
            "Objet créé !",
            ephemeral=True
        )

class ItemCreation3(discord.ui.Modal, title="Création d'un objet"):
    def __init__(self, item, interaction: discord.Interaction[ClientT]):
        super().__init__()
        self.item = item
        if self.item["sellable"]:
            self.sell_price = discord.ui.TextInput(placeholder="500...")
            self.add_item(discord.ui.Label(
                text="Prix de vente",
                component=self.sell_price
            ))
        if self.item["usable"]:
            self.use_description = discord.ui.TextInput(placeholder="Vous avez bien...", style=discord.TextStyle.paragraph)
            self.add_item(discord.ui.Label(
                text="Description lors de l'utilisation",
                component=self.use_description
            ))
            if self.item["use"]["type"] == "add_xp":
                self.amount = discord.ui.TextInput(placeholder="100...")
                self.add_item(discord.ui.Label(
                    text="Nombre d'XP",
                    component=self.amount
                ))
            if self.item["use"]["type"] in ["add_role", "mult_xp", "mult_money"]:
                options = []
                for role in interaction.guild.roles:
                    options.append(discord.SelectOption(label=role.name, value=str(role.id)))
                if not options:
                    self.stop()
                self.role = discord.ui.Select(options=options)
                self.add_item(discord.ui.Label(
                    text="Rôle",
                    component=self.role,
                ))
                self.time = discord.ui.TextInput(placeholder="10h")
                self.add_item(discord.ui.Label(
                    text="Temps",
                    description="Format : temps + min|h|d|w pour les minutes|heures|jours|semaines",
                    component=self.time
                ))
            if self.item["use"]["type"] in ["mult_xp", "mult_money"]:
                self.mult = discord.ui.TextInput(placeholder="2")
                self.add_item(discord.ui.Label(
                    text="Multiplicateur",
                    component=self.mult
                ))
            if self.item["use"]["type"] == "upgrade_nation":
                self.upgrade_type = discord.ui.Select(options=[
                    discord.SelectOption(label="Banque", value="bank", description="Permet de stocker de l'argent"),
                    discord.SelectOption(label="Entrepôt", value="warehouse",
                                         description="Permet de ctoker des objets"),
                    discord.SelectOption(label="Usine", value="factory",
                                         description="Permet d'automatiser la fabrication"),
                    discord.SelectOption(label="Ferme", value="farm", description="Permet d'automatiser la récolte"),
                    discord.SelectOption(label="Boutique en ligne", value="online_shop",
                                         description="Permet d'automatiser la vente")
                ])
                self.add_item(discord.ui.Label(
                    text="Type d'amélioration de nation",
                    component=self.upgrade_type
                ))
            if self.item["use"]["type"] == "automate":
                self.automate_type = discord.ui.Select(options=[
                    discord.SelectOption(label="Usine", value="factory",
                                         description="Permet d'automatiser la fabrication"),
                    discord.SelectOption(label="Ferme", value="farm", description="Permet d'automatiser la récolte"),
                    discord.SelectOption(label="Boutique en ligne", value="online_shop",
                                         description="Permet d'automatiser la vente")
                ])
                self.add_item(discord.ui.Label(
                    text="Type d'automatisation",
                    component=self.automate_type
                ))
                self.efficiency = discord.ui.TextInput(placeholder="1")
                self.add_item(discord.ui.Label(
                    text="Efficacité",
                    description="Influe sur le temps de fabrication/récolte ou le prix de vente (multiplicateur)",
                    component=self.efficiency
                ))



    async def on_submit(self, interaction: Interaction[ClientT], /) -> None:
        if self.item["sellable"]:
            try:
                self.item["sell_price"] = int(self.sell_price.value)
            except ValueError:
                await interaction.response.send_message(
                    "Prix de vente invalide",
                    view=ContinueView(
                        lambda: ItemCreation3(self.item, interaction)
                    ),
                    ephemeral=True
                )
                return
        if self.item["usable"]:
            self.item["use"]["description"] = self.use_description.value
            if self.item["use"]["type"] == "add_xp":
                try:
                    self.item["use"]["amount"] = int(self.amount.value)
                except ValueError:
                    await interaction.response.send_message(
                        "Informations complémentaires enregistrées.",
                        view=ContinueView(
                            lambda: ItemCreation3(self.item, interaction)
                        ),
                        ephemeral=True
                    )
                    return
            if self.item["use"]["type"] in ["add_role","mult_xp","mult_money"]:
                self.item["use"]["role"] = self.role.values[0]
                try:
                    test = parse_duration(self.time.value)
                except ValueError:
                    await interaction.response.send_message(
                        "Durée invalide",
                        view=ContinueView(
                            lambda: ItemCreation3(self.item, interaction)
                        ),
                        ephemeral=True
                    )
                    return
                self.item["use"]["time"] = self.time.value
            if self.item["use"]["type"] in ["mult_xp","mult_money"]:
                try:
                    self.item["use"]["mult"] = int(self.mult.value)
                except ValueError:
                    await interaction.response.send_message(
                        "Multiplicateur invalide",
                        view=ContinueView(lambda: ItemCreation3(self.item, interaction)),
                        ephemeral=True
                    )
                    return
            if self.item["use"]["type"] == "upgrade_nation":
                self.item["use"]["upgrade_type"] = self.upgrade_type.values[0]
            if self.item["use"]["type"] == "automate":
                self.item["use"]["automation_type"] = self.automate_type.values[0]
                try:
                    if int(self.efficiency.value) == 0:
                        await interaction.response.send_message("L'efficacité ne peut pas être 0", ephemeral=True, view=ContinueView(lambda: ItemCreation3(self.item, interaction)))
                    self.item["use"]["efficiency"] = int(self.efficiency.value)
                except ValueError:
                    await interaction.response.send_message(
                        "L'efficacité n'est pas valide",
                        view=ContinueView(lambda: ItemCreation3(self.item, interaction)),
                        ephemeral=True
                    )
                    return

        add_item(self.item, interaction.guild.id)
        await interaction.response.send_message(
            "Objet créé !",
            ephemeral=True
        )

class ContinueView(discord.ui.View):
    def __init__(self, modal_factory):
        super().__init__(timeout=180)
        self.modal_factory = modal_factory

    @discord.ui.button(label="Continuer", style=discord.ButtonStyle.primary)
    async def continue_button(
        self,
        interaction: discord.Interaction,
        button: discord.ui.Button
    ):
        await interaction.response.send_modal(self.modal_factory())

def add_item(new_item, guild_id):
    shop = Cf.get_shop(guild_id)
    last_id = 0
    for item in shop:
        if int(item) > last_id:
            last_id = int(item)
    id = str(last_id + 1)
    shop[id] = new_item
    Cf.set_shop(guild_id, shop)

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
    @commands.hybrid_command(name="add_item")
    @commands.has_permissions(administrator=True)
    async def add_item(self, ctx: commands.Context):
        """
        Ajoute un objet
        :param ctx: Context
        :return:
        """

        config = Cf.get_config(ctx.guild.id)

        if not config["enable_shop"]:
            await ctx.send(embed=discord.Embed(color=discord.Color.red(),
                                               description=f"Désolé, mais le shop n'est pas activée sur ce serveur !"),
                           ephemeral=True)
            return

        await ctx.interaction.response.send_modal(ItemCreation1())

    @guild_only
    @commands.hybrid_command(name="view_items")
    @app_commands.autocomplete()
    @commands.has_permissions(administrator=True)
    async def view_items(self, ctx: commands.Context):
        """
        Permet de voir les items ainsi que leurs effets
        :param ctx:
        :return:
        """
        config = Cf.get_config(ctx.guild.id)

        if not config["enable_shop"]:
            await ctx.send(embed=discord.Embed(color=discord.Color.red(),
                                               description=f"Désolé, mais le shop n'est pas activée sur ce serveur !"),
                           ephemeral=True)
            return

        shop = Cf.get_shop(ctx.guild.id)

        if not shop:
            await ctx.send(
                "Aucun objet.",
                ephemeral=True
            )
            return

        view = ItemsView(ctx, shop)

        await ctx.send(
            embed=view.create_embed(),
            view=view,
            ephemeral=True
        )

    @guild_only
    @commands.hybrid_command(name="shop_delete")
    @commands.has_permissions(administrator=True)
    async def shop_delete(self, ctx: commands.Context):
        """
        Retire un objet du shop et des inventaires
        :param ctx: Context
        :return:
        """
        config = Cf.get_config(ctx.guild.id)
        if not config["enable_shop"]:
            await ctx.send(embed=discord.Embed(color=discord.Color.red(),
                                               description=f"Désolé, mais le shop n'est pas activée sur ce serveur !"),
                           ephemeral=True)
            return

        shop = Cf.get_shop(ctx.guild.id)
        items = [
            (item_id, item)
            for item_id, item in shop.items()
        ]
        view = ShopPurchaseView(items, "delete")
        embed = discord.Embed(color=discord.Color.red(), description=f"Choisissez un objet à supprimer")
        await ctx.send(embed=embed, view=view, ephemeral=True)

async def setup(bot):
    await bot.add_cog(Shop(bot))