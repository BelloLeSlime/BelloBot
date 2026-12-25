import os
import discord
from discord.app_commands import guild_only
from discord.ext import commands
from discord import app_commands, components
import bot_package.custom_func as Cf
from bot_package.data import flamcoin_symbol, automatic_message
from datetime import datetime, UTC, timedelta
import re

def parse_duration(duration: str) -> datetime:
    match = re.fullmatch(r"(\d+)(s|min|h|d|w)", duration.lower())
    if match is None:
        raise ValueError("Durée invalide")

    amount = int(match.group(1))
    unit = match.group(2)

    now = datetime.now(UTC)

    if unit == "s":
        return now + timedelta(seconds=amount)
    elif unit == "min":
        return now + timedelta(minutes=amount)
    elif unit == "h":
        return now + timedelta(hours=amount)
    elif unit == "d":
        return now + timedelta(days=amount)
    elif unit == "w":
        return now + timedelta(weeks=amount)
    return now

class ItemSelect(discord.ui.Select):
    def __init__(self, items, page=0, callback_func=None, placeholder="Choisis un objet..."):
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
            placeholder=placeholder,
            options=options
        )

    async def callback(self, interaction: discord.Interaction):
        if self.callback_func:
            await self.callback_func(interaction, self.values[0])

class ItemSelection(discord.ui.View):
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

class PlaceSelect(discord.ui.Select):
    def __init__(self, places, callback_func=None, placeholder="Choisis un endroit..."):
        self.callback_func = callback_func
        options = [
            discord.SelectOption(
                label=place["name"][:100],
                value=str(place_id),
            )
            for place_id, place in places
        ]
        super().__init__(
            placeholder=placeholder,
            options=options
        )

    async def callback(self, interaction: discord.Interaction):
        if self.callback_func:
            await self.callback_func(interaction, self.values[0])

class NameModal(discord.ui.Modal, title="Renommer"):
    def __init__(self, callback_func=None):
        super().__init__()
        self.callback_func = callback_func
        self.name = discord.ui.TextInput(placeholder="Mine...")
        self.add_item(discord.ui.Label(
            text="Nom",
            component=self.name
        ))

    async def on_submit(self, interaction: discord.Interaction):
        await self.callback_func(interaction, self.name.value)

class DurationModal(discord.ui.Modal, title="Changer la durée"):
    def __init__(self, callback_func):
        super().__init__()
        self.callback_func = callback_func
        self.time = discord.ui.TextInput(placeholder="10min")
        self.add_item(discord.ui.Label(
            text="Durée",
            component=self.time,
            description=f"Format : temps + s|min|h|d|w (secondes, minutes, heures, jours, semaines). Ex : 5s"
        ))

    async def on_submit(self, interaction):
        time=self.time.value
        await self.callback_func(interaction, time)

class WeightModal(discord.ui.Modal, title="Attribution d'un poids à une ressource"):
    def __init__(self, callback_func=None):
        super().__init__()
        self.callback_func = callback_func
        self.weight = discord.ui.TextInput(placeholder="2...")
        self.add_item(discord.ui.Label(
            text="Poids",
            description=f"Le poids est la rareté d'une ressource. Plus le poids est élevé, plus il a de chance d'être reçu.",
            component=self.weight
        ))

    async def on_submit(self, interaction: discord.Interaction):
        await self.callback_func(interaction, self.weight.value)

class PlaceCreationModal(discord.ui.Modal, title="Création d'un endroit"):
    def __init__(self, callback_func):
        super().__init__()
        self.callback_func = callback_func
        self.name = discord.ui.TextInput(placeholder="Mine...")
        self.duration = discord.ui.TextInput(placeholder="10min...")
        self.add_item(discord.ui.Label(
            text="Nom de l'endroit",
            component=self.name
        ))
        self.add_item(discord.ui.Label(
            text="Durée de récolte",
            description=f"Format : temps + s|min|h|d|w (secondes, minutes, heures, jours, semaines). Ex : 5s",
            component=self.duration
        ))

    async def on_submit(self, interaction: discord.Interaction):
        await self.callback_func(interaction, self.name.value, self.duration.value)

class PlaceCreation(discord.ui.View):
    save_item_id = -1
    def __init__(self, ctx, place_id=None, callback_func=None, name=None, duration=None):
        super().__init__()
        self.ctx = ctx
        self.callback_func = callback_func
        self.shop=Cf.get_shop(ctx.guild.id)
        gather = Cf.get_gather(ctx.guild.id)
        if place_id:
            self.place_id = place_id
            self.place = gather[place_id]
        else:
            last_id = 0
            for place in gather:
                if int(place) > last_id:
                    last_id = int(place)
            self.place_id = str(last_id + 1)
            self.place = {
                "name": name,
                "duration": duration,
                "ressources": {}
            }
        if len(self.place["ressources"]) > 0:
            self.items = [(item_id, item) for item_id, item in self.shop.items() if item_id in self.place["ressources"]]
            self.change_weight_select = ItemSelect(self.items, callback_func=self.change_weight_item, placeholder="Changer le poids...")
            self.remove_ressource_select = ItemSelect(self.items, callback_func=self.remove_ressource, placeholder="Supprimer une ressource...")
            self.add_item(self.change_weight_select)
            self.add_item(self.remove_ressource_select)
        else:
            self.change_weight_select = None
            self.remove_ressource_select = None

    async def update(self, interaction: discord.Interaction):
        self.update_select()
        await interaction.response.edit_message(embed=self.create_embed(), view=self)

    def update_select(self):
        if len(self.place["ressources"]) > 0:
            if self.change_weight_select:
                self.remove_item(self.change_weight_select)
            if self.remove_ressource_select:
                self.remove_item(self.remove_ressource_select)
            self.items = [(item_id, item) for item_id, item in self.shop.items() if item_id in self.place["ressources"]]
            self.change_weight_select = ItemSelect(self.items, callback_func=self.change_weight_item,
                                                   placeholder="Changer le poids...")
            self.remove_ressource_select = ItemSelect(self.items, callback_func=self.remove_ressource,
                                                      placeholder="Supprimer une ressource...")
            self.add_item(self.change_weight_select)
            self.add_item(self.remove_ressource_select)
        else:
            if self.change_weight_select:
                self.remove_item(self.change_weight_select)
            if self.remove_ressource_select:
                self.remove_item(self.remove_ressource_select)
            self.change_weight_select = None
            self.remove_ressource_select = None

    def create_embed(self):
        embed = discord.Embed(color=discord.Color.blue(), description=f"- {self.place["name"]} | {self.place['duration']}")
        for item_id, weight in self.place["ressources"].items():
            item = self.shop[item_id]
            embed.description+=f"\n> **{item["emoji"]} {item["name"]}** : {weight}"
        return embed

    async def add_ressource(self, interaction, weight):
        try:
            if int(weight) == 0:
                await interaction.response.send_message("Le poids ne peut pas être égal à 0", ephemeral=True)
        except ValueError:
            await interaction.repsonse.send_message("Le poids que vous avez choisi n'est pas valide", ephemeral=True)
            return
        self.place["ressources"][self.save_item_id] = int(weight)
        await self.update(interaction)

    async def add_ressource_item(self, interaction, item_id):
        self.save_item_id = item_id
        modal = WeightModal(self.add_ressource)
        await interaction.response.send_modal(modal)

    async def change_weight(self, interaction, weight):
        try:
            if int(weight) == 0:
                await interaction.response.send_message("Le poids ne peut pas être égal à 0", ephemeral=True)
        except ValueError:
            await interaction.repsonse.send_message("Le poids que vous avez choisi n'est pas valide", ephemeral=True)
            return
        self.place["ressources"][self.save_item_id] = int(weight)
        await self.update(interaction)

    async def change_weight_item(self, interaction, item_id):
        self.save_item_id = item_id
        modal = WeightModal(self.change_weight)
        await interaction.response.send_modal(modal)

    async def remove_ressource(self, interaction, item_id):
        del self.place["ressources"][item_id]
        await self.update(interaction)

    async def rename(self, interaction, name):
        self.place["name"] = name
        await self.update(interaction)

    async def change_duration(self, interaction, duration):
        try:
            test=parse_duration(duration)
        except ValueError:
            await interaction.response.send_message("Votre durée n'est pas valide", ephemeral=True)
            return
        self.place["duration"] = duration
        await self.update(interaction)

    @discord.ui.button(label="Ajouter une ressource", style=discord.ButtonStyle.green)
    async def add_ressource_button(self, interaction, button):
        items = [
            (item_id, item) for item_id, item in self.shop.items() if not item_id in self.place["ressources"]
        ]
        view = ItemSelection(items, self.add_ressource_item)
        embed = discord.Embed(color=discord.Color.blue(), description=f"Choisis un objet à mettre en ressource")
        await interaction.response.edit_message(view=view, embed=embed)

    @discord.ui.button(label="Renommer", style=discord.ButtonStyle.secondary)
    async def rename_button(self, interaction, button):
        modal = NameModal(self.rename)
        await interaction.response.send_modal(modal)

    @discord.ui.button(label="Changer la durée", style=discord.ButtonStyle.secondary)
    async def change_duration_button(self, interaction, button):
        modal = DurationModal(self.change_duration)
        await interaction.response.send_modal(modal)

    @discord.ui.button(label="Valider", style=discord.ButtonStyle.blurple)
    async def validate(self, interaction, button):
        if not self.place["ressources"]:
            await interaction.response.send_message("Vous ne pouvez pas créer un endroit sans rien", ephemeral=True)
            return
        gather = Cf.get_gather(self.ctx.guild.id)
        gather[self.place_id] = self.place
        Cf.set_gather(self.ctx.guild.id, gather)
        await self.callback_func(interaction)

class GatherConfig(discord.ui.View):
    def __init__(self, ctx):
        super().__init__()
        self.ctx = ctx
        self.gather = Cf.get_gather(ctx.guild.id)
        self.shop = Cf.get_shop(ctx.guild.id)

        self.places = [(place_id, place) for place_id, place in self.gather.items()]
        if len(self.gather)>0:
            self.edit_place_select = PlaceSelect(self.places, self.edit_place, "Modifier un endroit...")
            self.remove_place_select = PlaceSelect(self.places, self.remove_place, "Supprimer un endroit...")
            self.add_item(self.edit_place_select)
            self.add_item(self.remove_place_select)
        else:
            self.edit_place_select=None
            self.remove_place_select=None

    async def update(self, interaction):
        self.update_gather()
        self.update_select()
        self.add_place_button.disabled = len(self.gather) == 25
        await interaction.response.edit_message(embed=self.create_embed(), view=self)

    def update_select(self):
        if len(self.gather)>0:
            self.places = [(place_id, place) for place_id, place in self.gather.items()]
            if self.edit_place_select:
                self.remove_item(self.edit_place_select)
            if self.remove_place_select:
                self.remove_item(self.remove_place_select)
            self.edit_place_select = PlaceSelect(self.places, self.edit_place, "Modifier un endroit...")
            self.remove_place_select = PlaceSelect(self.places, self.remove_place, "Supprimer un endroit...")
            self.add_item(self.edit_place_select)
            self.add_item(self.remove_place_select)
        else:
            if self.edit_place_select:
                self.remove_item(self.edit_place_select)
            if self.remove_place_select:
                self.remove_item(self.remove_place_select)
            self.edit_place_select=None
            self.remove_place_select=None

    def update_gather(self):
        self.gather = Cf.get_gather(self.ctx.guild.id)

    def create_embed(self):
        embed = discord.Embed(color=discord.Color.green(), title="Configuration du Gather", description="")
        for place_id, place in self.gather.items():
            embed.description += f"- **{place["name"]}** : {place["duration"]}"
            for item_id, weight in place["ressources"].items():
                item = self.shop[item_id]
                embed.description += f"\n> {item["emoji"]} {item["name"]} : {weight}"
            embed.description+="\n\n"
        return embed

    async def add_place(self, interaction: discord.Interaction, name, duration):
        try:
            test = parse_duration(duration)
        except ValueError:
            await interaction.response.send_message("La durée que vous avez indiquée n'est pas valide", ephemeral=True)
            return
        view = PlaceCreation(self.ctx, callback_func=self.update, name=name, duration=duration)
        embed = view.create_embed()
        await interaction.response.edit_message(embed=embed, view=view)

    async def edit_place(self, interaction, place_id):
        view = PlaceCreation(self.ctx, callback_func=self.update, place_id=place_id)
        embed = view.create_embed()
        await interaction.response.edit_message(embed=embed, view=view)

    async def remove_place(self, interaction, place_id):
        del self.gather[place_id]
        Cf.set_gather(self.ctx.guild.id, self.gather)

        for user_id in os.listdir(f"files/user_info/{interaction.guild_id}/"):
            user_id = user_id.removesuffix(".json")
            user_data = Cf.get_user_data(user_id, interaction.guild_id)
            for place_id in user_data["gathering"]:
                if not place_id in self.gather:
                    del user_data["gathering"][place_id]
            Cf.set_user_data(user_id, interaction.guild.id, user_data)

        nations = Cf.get_nations(interaction.guild_id)
        for nation_id, nation in nations.items():
            for location_id, location in nation["automation"]["farm"]:
                if not location["place"] in self.gather:
                    location["place"] = None
                    if location["state"] == "working":
                        location["state"] = "ready"
                        location["gathering"] = None
        Cf.set_nations(interaction.guild.id, nations)

        await self.update(interaction)

    @discord.ui.button(label="Créer un lieu de récolte", style=discord.ButtonStyle.green)
    async def add_place_button(self, interaction, button):
        modal = PlaceCreationModal(self.add_place)
        await interaction.response.send_modal(modal)

async def place_autocomplete(interaction, current):
    return [app_commands.Choice(name=place["name"], value=place_id) for place_id, place in Cf.get_gather(interaction.guild.id).items()]

class Gather(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @guild_only()
    @commands.hybrid_command(name="gather")
    @app_commands.autocomplete(place=place_autocomplete)
    async def gather(self, ctx: commands.Context, place: str):
        """
        Permet de récolter des ressources
        :param ctx:
        :param place: Lieu dans lequel chercher des ressources
        :return:
        """
        config = Cf.get_config(ctx.guild.id)
        if not config["enable_shop"]:
            await ctx.send(embed=discord.Embed(color=discord.Color.red(),
                                               description=f"Désolé, mais le shop n'est pas activée sur ce serveur !"),
                           ephemeral=True)
            return

        gather = Cf.get_gather(ctx.guild.id)
        if not place in gather:
            await ctx.send("Cet endroit n'existe pas", ephemeral=True)
            return

        user_data = Cf.get_user_data(ctx.author.id, ctx.guild.id)
        if user_data["gathering"]:
            await ctx.send(f"Vous êtes déjà en train de récolter des ressources dans **{gather[user_data["gathering"]]["name"]}**. Soyez patient !", ephemeral=True)
            return

        user_data["gathering"] = place
        user_data["finished_gathering"] = datetime.isoformat(parse_duration(gather[place]["duration"]))
        Cf.set_user_data(ctx.author.id, ctx.guild.id, user_data)
        await ctx.send(f"Vous êtes bien en train de récolter des ressources dans {gather[place]["name"]}. Vous aurez fini dans {gather[place]["duration"]}.", ephemeral=True)

    @guild_only()
    @commands.has_permissions(administrator=True)
    @commands.hybrid_command(name="gather_config")
    async def gather_config(self, ctx: commands.Context):
        """
        ADMIN SEULEMENT - Permet de configurer les endroits où l'on peut récolter des ressources
        :param ctx:
        :return:
        """
        config = Cf.get_config(ctx.guild.id)
        if not config["enable_shop"]:
            await ctx.send(embed=discord.Embed(color=discord.Color.red(),
                                               description=f"Désolé, mais le shop n'est pas activée sur ce serveur !"),
                           ephemeral=True)
            return
        view = GatherConfig(ctx)
        embed = view.create_embed()
        await ctx.send(embed=embed, view=view, ephemeral=True)

async def setup(bot):
    await bot.add_cog(Gather(bot))