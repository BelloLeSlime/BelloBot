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
            await self.callback_func(self.values[0], interaction)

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

class DurationModal(discord.ui.Modal, title="Définir une durée"):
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
        await self.callback_func(time, interaction)

class CraftCreation(discord.ui.View):
    def __init__(self, ctx: commands.Context, action="creation", recipe_id=None, callback_func=None):
        super().__init__()
        self.action=action
        self.callback_func = callback_func
        if recipe_id is not None:
            self.recipe_id = recipe_id
            craft = Cf.get_craft(ctx.guild.id)
            self.recipe = craft[self.recipe_id]
        else:
            craft = Cf.get_craft(ctx.guild.id)
            last_id = 0
            for recipe in craft:
                if int(recipe) > last_id:
                    last_id = int(recipe)
            self.recipe_id = str(last_id + 1)
            self.recipe = {
                "input": {},
                "output": {},
                "duration": "0s"
            }
        self.shop = Cf.get_shop(ctx.guild.id)

    def create_embed(self):
        embed = discord.Embed(color=discord.Color.green(), description="")
        ingredients_str = ""
        for ingredient, amount in self.recipe["input"].items():
            item_name = self.shop[ingredient]["emoji"]+" "+self.shop[ingredient]["name"]
            ingredients_str += f"**{item_name} x {amount}** + "
        ingredients_str = ingredients_str.removesuffix(" + ")
        products_str = ""
        for ingredient, amount in self.recipe["output"].items():
            item_name = self.shop[ingredient]["emoji"] + " " + self.shop[ingredient]["name"]
            products_str += f"**{item_name} x {amount}** + "
        products_str = products_str.removesuffix(" + ")
        embed.description = f"{ingredients_str} -> {products_str} \n> Durée : {self.recipe["duration"]}"
        return embed

    async def refresh(self, interaction):
        embed = self.create_embed()
        await interaction.response.edit_message(embed=embed, view=self)

    async def add_ingredient(self, item, interaction):
        if item in self.recipe["input"]:
            self.recipe["input"][item] += 1
        else:
            self.recipe["input"][item] = 1
        await self.refresh(interaction)

    async def remove_ingredient(self, item, interaction):
        if self.recipe["input"][item] > 1:
            self.recipe["input"][item] -= 1
        else:
            del self.recipe["input"][item]
        await self.refresh(interaction)

    async def add_product(self, item, interaction):
        if item in self.recipe["output"]:
            self.recipe["output"][item] += 1
        else:
            self.recipe["output"][item] = 1
        await self.refresh(interaction)

    async def remove_product(self, item, interaction):
        if self.recipe["output"][item] > 1:
            self.recipe["output"][item] -= 1
        else:
            del self.recipe["output"][item]
        await self.refresh(interaction)

    async def change_duration(self, duration, interaction):
        try:
            test = parse_duration(duration)
        except ValueError:
            await interaction.repsonse.send_message(f"Votre durée est invalide", ephemeral=True)
        self.recipe["duration"] = duration
        await self.refresh(interaction)

    @discord.ui.button(label="Ajouter un ingrédient", style=discord.ButtonStyle.green)
    async def add_ingredient_button(self, interaction, button):
        embed = discord.Embed(color=discord.Color.blue(), description="Choisis un ingrédient à rajouter.")
        items = [
            (item_id, item)
            for item_id, item in self.shop.items()
        ]
        view = ItemSelection(items, self.add_ingredient)
        await interaction.response.edit_message(embed=embed, view=view)

    @discord.ui.button(label="Retirer un ingrédient", style=discord.ButtonStyle.red)
    async def remove_ingredient_button(self, interaction, button):
        if not self.recipe["input"]:
            await interaction.response.send_message(f"Il n'y a pas encore d'ingrédient", ephemeral=True)
            return
        embed = discord.Embed(color=discord.Color.blue(), description="Choisis un ingrédient à retirer.")
        items = [
            (item_id, self.shop[item_id])
            for item_id in self.recipe["input"].keys()
        ]
        view = ItemSelection(items, self.remove_ingredient)
        await interaction.response.edit_message(embed=embed, view=view)

    @discord.ui.button(label="Ajouter un produit", style=discord.ButtonStyle.green)
    async def add_product_button(self, interaction, button):
        embed = discord.Embed(color=discord.Color.blue(), description="Choisis un produit à rajouter.")
        items = [
            (item_id, item)
            for item_id, item in self.shop.items()
        ]
        view = ItemSelection(items, self.add_product)
        await interaction.response.edit_message(embed=embed, view=view)

    @discord.ui.button(label="Retirer un produit", style=discord.ButtonStyle.red)
    async def remove_product_button(self, interaction, button):
        if not self.recipe["output"]:
            await interaction.response.send_message(f"Il n'y a pas encore de produit", ephemeral=True)
            return
        embed = discord.Embed(color=discord.Color.blue(), description="Choisis un produit à retirer.")
        items = [
            (item_id, self.shop[item_id])
            for item_id in self.recipe["output"].keys()
        ]
        view = ItemSelection(items, self.remove_product)
        await interaction.response.edit_message(embed=embed, view=view)

    @discord.ui.button(label="Changer la durée", style=discord.ButtonStyle.secondary)
    async def change_duration_button(self, interaction, button):
        modal = DurationModal(self.change_duration)
        await interaction.response.send_modal(modal)

    @discord.ui.button(label="Valider", style=discord.ButtonStyle.blurple)
    async def validate(self, interaction, button):
        if not self.recipe["input"]:
            await interaction.response.send_message(f"Il faut au moins un ingrédient", ephemeral=True)
            return
        if not self.recipe["output"]:
            await interaction.response.send_message(f"Il faut au moins un produit", ephemeral=True)
            return
        if self.recipe["input"] == self.recipe["output"]:
            await interaction.response.send_message(f"Cette recette est complètement inutile, fait un effort", ephemeral=True)
            return
        craft = Cf.get_craft(interaction.guild.id)
        if self.action == "creation":
            if self.recipe in craft.values():
                await interaction.response.send_message(f"Cette recette existe déjà", ephemeral=True)
                return
            craft[self.recipe_id] = self.recipe
        elif self.action == "edition":
            craft[self.recipe_id] = self.recipe
        Cf.set_craft(interaction.guild.id, craft)
        await self.callback_func(interaction)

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

class CraftPanel(discord.ui.View):
    def __init__(self, ctx):
        super().__init__()
        self.ctx = ctx
        self.page=0
        self.craft = Cf.get_craft(ctx.guild.id)
        self.shop = Cf.get_shop(ctx.guild.id)
        self.max_pages=max(1, (len(self.craft) + 24) // 25)

        if len(self.craft) > 0:
            self.edit_recipe_select = CraftSelect(self.craft, self.shop, self.page, self.edit_recipe, "Modifier une recette...")
            self.add_item(self.edit_recipe_select)
            self.remove_recipe_select = CraftSelect(self.craft, self.shop, self.page, self.remove_recipe, "Supprimer un recette...")
            self.add_item(self.remove_recipe_select)
        else:
            self.edit_recipe_select=None
            self.remove_recipe_select=None

    async def update(self, interaction):
        self.update_craft()
        self.update_buttons()
        self.update_select()
        embed = self.create_embed()
        await interaction.response.edit_message(embed=embed, view=self)

    def update_select(self):
        if len(self.craft) > 0:
            if self.edit_recipe_select:
                self.remove_item(self.edit_recipe_select)
            self.edit_recipe_select = CraftSelect(self.craft, self.shop, self.page, self.edit_recipe, "Modifier un recette...")
            self.add_item(self.edit_recipe_select)

            if self.remove_recipe_select:
                self.remove_item(self.remove_recipe_select)
            self.remove_recipe_select = CraftSelect(self.craft, self.shop, self.page, self.remove_recipe,"Supprimer un recette...")
            self.add_item(self.remove_recipe_select)
        else:
            if self.edit_recipe_select:
                self.remove_item(self.edit_recipe_select)
            if self.remove_recipe_select:
                self.remove_item(self.remove_recipe_select)

    def update_craft(self):
        self.craft = Cf.get_craft(self.ctx.guild.id)

    def update_buttons(self):
        self.previous.disabled = self.page == 0
        self.next.disabled = self.page >= self.max_pages - 1

    def create_embed(self):
        embed = discord.Embed(color=discord.Color.blue(),title="Recettes du serveur", description="")
        start = self.page*25
        end = start + 25
        for recipe_id, recipe in list(self.craft.items())[start:end]:
            input_str = ""
            for item_id, amount in recipe["input"].items():
                item = self.shop[item_id]
                input_str+=f"**{item["emoji"]} {item["name"]} x {amount}** + "
            input_str=input_str.removesuffix(" + ")
            output_str = ""
            for item_id, amount in recipe["output"].items():
                item = self.shop[item_id]
                output_str += f"**{item["emoji"]} {item["name"]} x {amount}** + "
            output_str=output_str.removesuffix(" + ")
            recipe_str = f"- {input_str} -> {output_str}\n> Durée : {recipe["duration"]}\n"
            embed.description += recipe_str
        embed.set_footer(text=f"Page {self.page+1}/{self.max_pages} • {len(self.craft)} recettes")
        return embed

    async def edit_recipe(self, interaction: discord.Interaction, recipe_id):
        view = CraftCreation(self.ctx, "edition", recipe_id=recipe_id, callback_func=self.update)
        await interaction.response.edit_message(embed=view.create_embed(), view=view)

    async def remove_recipe(self, interaction: discord.Interaction, recipe_id):
        del self.craft[recipe_id]
        Cf.set_craft(interaction.guild.id, self.craft)

        for user_id in os.listdir(f"files/user_info/{interaction.guild_id}/"):
            user_id = user_id.removesuffix(".json")
            user_data = Cf.get_user_data(user_id, interaction.guild_id)
            for recipe_id in user_data["unlocked_recipes"]:
                if not recipe_id in self.craft:
                    user_data["unlocked_recipes"].remove(recipe_id)
            for recipe_id in user_data["crafting"]:
                if not recipe_id in self.craft:
                    del user_data["crafting"][recipe_id]
            Cf.set_user_data(user_id, interaction.guild.id, user_data)

        nations = Cf.get_nations(interaction.guild_id)
        for nation_id, nation in nations.items():
            for location_id, location in nation["automation"]["factory"]:
                if not location["craft"] in self.craft:
                    location["craft"] = None
                    if location["state"] == "working":
                        location["state"] = "ready"
                        location["crafting"] = None
        Cf.set_nations(interaction.guild.id, nations)

        await self.update(interaction)

    @discord.ui.button(label="Ajouter une recette", style=discord.ButtonStyle.green)
    async def add_recipe(self, interaction, button):
        view = CraftCreation(self.ctx, "creation", callback_func=self.update)
        await interaction.response.edit_message(embed=view.create_embed(), view=view)

    @discord.ui.button(label="Précédent", style=discord.ButtonStyle.secondary)
    async def previous(self, interaction: discord.Interaction, button: discord.ui.Button):
        self.page -= 1
        await self.update(interaction)

    @discord.ui.button(label="Suivant", style=discord.ButtonStyle.secondary)
    async def next(self, interaction: discord.Interaction, button: discord.ui.Button):
        self.page += 1
        await self.update(interaction)

class WorkbenchSelect(discord.ui.Select):
    def __init__(self, ctx, craft, shop, user_data, page, callback_func, placeholder="Choisissez une recette..."):
        self.callback_func = callback_func
        options = []
        start = page * 25
        end = start + 25
        for recipe_id in user_data["unlocked_recipes"][start:end]:
            recipe = craft[recipe_id]
            output_str = ""
            for item_id, amount in recipe["output"].items():
                output_str += f"{shop[item_id]["emoji"]} {shop[item_id]["name"]} x {amount} + "
            output_str = output_str.removesuffix(" + ")
            options.append(discord.SelectOption(label=f"Recette -> {output_str}"[:100], value=recipe_id))
        super().__init__(options=options, placeholder=placeholder)

    async def callback(self, interaction: discord.Interaction):
        await self.callback_func(interaction, self.values[0])

class WorkbenchRecipeSelect(discord.ui.View):
    def __init__(self, ctx, craft, shop, user_data, recipe_id, callback_func):
        super().__init__()
        self.ctx = ctx
        self.user_data = user_data
        self.craft = craft
        self.shop = shop
        self.recipe_id = recipe_id
        self.recipe = craft[recipe_id]
        self.callback_func = callback_func
        self.crafting = recipe_id in self.user_data["crafting"]

        self.can_craft = True
        for item_id, amount in self.recipe["input"].items():
            if not item_id in self.user_data["items"]:
                self.can_craft = False
                break
            if self.user_data["items"][item_id] < amount:
                self.can_craft = False
                break
        self.craft_button.disabled = not self.can_craft or self.crafting

    def create_embed(self):
        input_str = ""
        for item_id, amount in self.recipe["input"].items():
            item = self.shop[item_id]
            input_str += f"**{item["emoji"]} {item["name"]} x {amount}** + "
        input_str = input_str.removesuffix(" + ")

        output_str = ""
        for item_id, amount in self.recipe["output"].items():
            item = self.shop[item_id]
            output_str += f"**{item["emoji"]} {item["name"]} x {amount}** + "
        output_str = output_str.removesuffix(" + ")
        embed = discord.Embed(
            color=discord.Color.orange() if self.crafting else discord.Color.green() if self.can_craft else discord.Color.red(),
            title="Établi",
            description=f"""
{input_str} -> {output_str}
> Durée : {self.recipe["duration"]}
"""
        )
        return embed

    @discord.ui.button(label="Fabriquer", style=discord.ButtonStyle.green)
    async def craft_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        self.user_data = Cf.get_user_data(interaction.user.id, interaction.guild_id)
        self.can_craft = True
        for item_id, amount in self.recipe["input"].items():
            if not item_id in self.user_data["items"]:
                self.can_craft = False
                break
            if self.user_data["items"][item_id] < amount:
                self.can_craft = False
                break
        if not self.can_craft or self.crafting:
            await interaction.response.send_message("Vous ne pouvez fabriquer, vous manquez d'objets. Tu te croyais malin à dépenser tes items avant de cliquer sur Fabriquer, hein ?", ephemeral=True)
            return
        for item_id, amount in self.recipe["input"].items():
            self.user_data["items"][item_id] -= amount
            if self.user_data["items"][item_id] == 0:
                del self.user_data["items"][item_id]
        finished = parse_duration(self.recipe["duration"])
        if finished == datetime.now(UTC):
            for item_id, amount in self.recipe["output"].items():
                if not item_id in self.user_data["items"]:
                    self.user_data["items"][item_id] = amount
                else:
                    self.user_data["items"][item_id] += amount
        else:
            self.user_data["crafting"][self.recipe_id] = finished.isoformat()
        Cf.set_user_data(self.ctx.author.id, self.ctx.guild.id, self.user_data)
        await self.callback_func(interaction)

    @discord.ui.button(label="Retour", style=discord.ButtonStyle.secondary)
    async def back(self, interaction, button):
        await self.callback_func(interaction)

class Workbench(discord.ui.View):
    def __init__(self, ctx):
        super().__init__()
        self.ctx = ctx
        self.user_data = Cf.get_user_data(ctx.author.id, ctx.guild.id)
        self.page = 0
        self.max_pages = max(1, (len(self.user_data["unlocked_recipes"]) + 24) // 25)
        self.craft = Cf.get_craft(ctx.guild.id)
        self.shop = Cf.get_shop(ctx.guild.id)

        self.select = WorkbenchSelect(self.ctx, self.craft, self.shop, self.user_data, self.page, self.select_recipe)
        self.add_item(self.select)

        self.update_buttons()
        self.update_unlocked_recipes()

    async def update(self, interaction):
        self.user_data = Cf.get_user_data(ctx.author.id, ctx.guild.id)
        self.update_unlocked_recipes()
        self.update_buttons()
        self.update_select()
        embed = self.create_embed()
        await interaction.response.edit_message(embed=embed, view=self)

    async def select_recipe(self, interaction, recipe_id):
        view = WorkbenchRecipeSelect(self.ctx, self.craft, self.shop, self.user_data, recipe_id, self.update)
        embed = view.create_embed()
        await interaction.response.edit_message(embed=embed, view=view)

    def update_unlocked_recipes(self):
        for recipe_id, recipe in self.craft.items():
            if recipe_id in self.user_data["unlocked_recipes"]:
                continue
            for item_id in recipe["input"].keys():
                if item_id in self.user_data["items"]:
                    self.user_data["unlocked_recipes"].append(recipe_id)
                    Cf.set_user_data(self.ctx.author.id, self.ctx.guild.id, self.user_data)
                    break

    def update_select(self):
        self.remove_item(self.select)
        self.select = self.select = WorkbenchSelect(self.ctx, self.craft, self.shop, self.user_data, self.page, self.select_recipe)
        self.add_item(self.select)

    def update_buttons(self):
        self.previous.disabled = self.page == 0
        self.next.disabled = self.page >= self.max_pages - 1

    def create_embed(self):
        unlocked_recipes = self.user_data["unlocked_recipes"]
        embed = discord.Embed(color=discord.Color.blue(), title="Établi", description="")
        start = self.page*25
        end = start + 25
        for recipe_id in unlocked_recipes[start:end]:
            recipe = self.craft[recipe_id]

            input_str = ""
            for item_id, amount in recipe["input"].items():
                item = self.shop[item_id]
                input_str += f"**{item["emoji"]} {item["name"]} x {amount}** + "
            input_str = input_str.removesuffix(" + ")

            output_str = ""
            for item_id, amount in recipe["output"].items():
                item = self.shop[item_id]
                output_str += f"**{item["emoji"]} {item["name"]} x {amount}** + "
            output_str = output_str.removesuffix(" + ")

            can_craft = True
            for item_id, amount in recipe["input"].items():
                if not item_id in self.user_data["items"]:
                    can_craft = False
                    break
                if self.user_data["items"][item_id] < amount:
                    can_craft = False
                    break

            crafting = recipe_id in self.user_data["crafting"]

            recipe_str = f"- {output_str} {"🕔" if crafting else "✅" if can_craft else "❌"}\n> Nécessite : {input_str}\n> Durée : {recipe["duration"]}\n"
            embed.description += recipe_str
        embed.set_footer(text=f"Page {self.page+1}/{self.max_pages} • {len(unlocked_recipes)} recettes débloquées")
        return embed

    @discord.ui.button(label="Précédent", style=discord.ButtonStyle.secondary)
    async def previous(self, interaction: discord.Interaction, button: discord.ui.Button):
        self.page -= 1
        await self.update(interaction)

    @discord.ui.button(label="Suivant", style=discord.ButtonStyle.secondary)
    async def next(self, interaction: discord.Interaction, button: discord.ui.Button):
        self.page += 1
        await self.update(interaction)

class Craft(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @guild_only()
    @commands.hybrid_command(name="craft")
    async def craft(self, ctx: commands.Context):
        """
        Permet de combiner plusieurs objets pour en faire un ou plusieurs autres
        :param ctx:
        :return:
        """
        config = Cf.get_config(ctx.guild.id)
        if not config["enable_shop"]:
            await ctx.send(embed=discord.Embed(color=discord.Color.red(),
                                               description=f"Désolé, mais le shop n'est pas activée sur ce serveur !"),
                           ephemeral=True)
            return

        user_data = Cf.get_user_data(ctx.author.id, ctx.guild.id)
        if not user_data["unlocked_recipes"]:
            await ctx.send("Vous n'avez aucune recette de débloquée", ephemeral=True)
            return

        view = Workbench(ctx)
        embed = view.create_embed()
        await ctx.send(embed=embed, view=view, ephemeral=True)

    @guild_only()
    @commands.has_permissions(administrator=True)
    @commands.hybrid_command(name="edit_crafts")
    async def edit_crafts(self, ctx: commands.Context):
        """
        ASMIN SEULEMENT - Affiche le panel d'édition des crafts
        :param ctx:
        :return:
        """
        config = Cf.get_config(ctx.guild.id)
        if not config["enable_shop"]:
            await ctx.send(embed=discord.Embed(color=discord.Color.red(),
                                               description=f"Désolé, mais le shop n'est pas activée sur ce serveur !"),
                           ephemeral=True)
            return

        view = CraftPanel(ctx)
        embed = view.create_embed()
        await ctx.send(embed=embed, view=view, ephemeral=True)

async def setup(bot):
    await bot.add_cog(Craft(bot))