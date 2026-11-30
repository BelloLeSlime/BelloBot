import discord
from discord.app_commands import guild_only
from discord.ext import commands
import bot_package.custom_func as Cf
from discord import app_commands
from bot_package.data import automatic_message

class RememberCreation(discord.ui.Modal, title="Création d'un remember"):
    def __init__(self, guild_id, profile):
        super().__init__()
        self.content = discord.ui.TextInput(placeholder="Tu es...", style=discord.TextStyle.paragraph)
        self.profile = discord.ui.Select(options=profile_options(guild_id), placeholder="Choisis un profil", required=False)
        self.add_item(discord.ui.Label(
            text="Contenu",
            component=self.content
        ))
        self.add_item(discord.ui.Label(
            text="Profil",
            component=self.profile
        ))
        self.default_profile = profile

    async def on_submit(self, interaction: discord.Interaction):
        content = self.content.value
        profile=self.profile.values[0] if self.profile.values else self.default_profile

        remembers = Cf.get_remembers(interaction.guild.id)
        if not profile in remembers:
            remembers[profile] = {}
        remembersp = remembers[profile]
        ints = [int(key) for key in remembersp.keys()]
        next_id = max(ints) + 1 if remembersp else 0
        remembersp[next_id] = content
        Cf.set_remembers(interaction.guild.id, remembers)

        await interaction.response.send_message(embed=get_remembers_embed(interaction.guild.id, profile), view=RememberPanel(profile), ephemeral=True)

class RememberPanel(discord.ui.View):
    def __init__(self, profile, page=0):
        super().__init__(timeout=180)
        self.profile = profile
        self.page = page

    @discord.ui.button(label="Nouveau remember", style=discord.ButtonStyle.green, row=0)
    async def create_alarm(self, interaction: discord.Interaction, item):
        remembers = Cf.get_remembers(interaction.guild.id)
        if remembers.get(self.profile):
            if len(remembers[self.profile]) == 24:
                await interaction.response.send_message("Vous ne pouvez ajouter que 24 remembers par profil !", ephemeral=True)
        await interaction.response.send_modal(
            RememberCreation(interaction.guild.id, self.profile)
        )

    @discord.ui.button(label="Supprimer un remember", style=discord.ButtonStyle.red, row=0)
    async def delete_alarm(self, interaction: discord.Interaction, item):
        remembers = Cf.get_remembers(interaction.guild.id)

        if not remembers.get(self.profile):
            await interaction.response.send_message(
                "Vous n'avez pas de remember à supprimer, créez-en une avec le `/remembers` !",
                ephemeral=True
            )
            return

        await interaction.response.send_message(
            embed=discord.Embed(
                color=discord.Color.blue(),
                description=f"Veuillez choisir un remember à supprimer pour {self.profile}"
            ),
            view=RemoveRemember(interaction.guild.id, self.profile),
            ephemeral=True
        )

    @discord.ui.button(label="<", style=discord.ButtonStyle.gray, row=1)
    async def previous_page(self, interaction: discord.Interaction, item):
        self.page = max(0, self.page - 1)

        await interaction.response.edit_message(
            embed=get_remembers_embed(
                interaction.guild.id,
                self.profile,
                self.page
            ),
            view=self
        )

    @discord.ui.button(label=">", style=discord.ButtonStyle.gray, row=1)
    async def next_page(self, interaction: discord.Interaction, item):
        remembers = Cf.get_remembers(interaction.guild.id)

        # Calcul du nombre de pages
        total_pages = get_remembers_page_count(remembers.get(self.profile, {}))

        self.page = min(self.page + 1, total_pages - 1)

        await interaction.response.edit_message(
            embed=get_remembers_embed(
                interaction.guild.id,
                self.profile,
                self.page
            ),
            view=self
        )

    @discord.ui.button(label="Actualiser", style=discord.ButtonStyle.gray, row=2)
    async def refresh(self, interaction: discord.Interaction, item):
        await interaction.response.edit_message(
            embed=get_remembers_embed(
                interaction.guild.id,
                self.profile,
                self.page
            ),
            view=self
        )

    @discord.ui.button(label="Changer de profil", style=discord.ButtonStyle.blurple, row=2)
    async def change_profile(self, interaction: discord.Interaction, item):
        await interaction.response.send_message(
            "Choisis un profil",
            view=ChangeProfile(interaction.guild.id),
            ephemeral=True
        )

class RemoveRememberSelect(discord.ui.Select):
    def __init__(self, guild_id: int, profile: str):
        self.profile = profile
        options = []
        remembers = Cf.get_remembers(guild_id)[profile]
        for id, remember in remembers.items():
            label = f"{id} : {(remember[:30]+"...") if len(remember)>30 else remember}"
            options.append(discord.SelectOption(label=label, value=id))
        super().__init__(
            placeholder="Choisis un remember à supprimer",
            options=options
        )

    async def callback(self, interaction: discord.Interaction):
        id = self.values[0]
        remembers = Cf.get_remembers(interaction.guild.id)
        del remembers[self.profile][id]
        Cf.set_remembers(interaction.guild.id, remembers)
        await interaction.response.send_message(f"Le remember **{id}** a bien été supprimé.", ephemeral=True)

class RemoveRemember(discord.ui.View):
    def __init__(self, guild_id, profile):
        super().__init__()
        self.add_item(RemoveRememberSelect(guild_id, profile))

class ChangeProfileSelect(discord.ui.Select):
    def __init__(self, guild_id):
        super().__init__(
            placeholder="Choisis un profil",
            options=profile_options(guild_id)
        )

    async def callback(self, interaction: discord.Interaction):
        await interaction.response.send_message(embed=get_remembers_embed(interaction.guild.id, self.values[0]), view=RememberPanel(self.values[0]), ephemeral=True)

class ChangeProfile(discord.ui.View):
    def __init__(self, guild_id):
        super().__init__()
        self.add_item(ChangeProfileSelect(guild_id))

async def profile_autocomplete(interaction: discord.Interaction, current: str):
    return ([app_commands.Choice(name="BelloBot", value="BelloBot")] +
            [app_commands.Choice(name=profile, value=profile) for profile in Cf.get_profiles(interaction.guild.id)])

def profile_options(guild_id):
  return ([discord.SelectOption(label="BelloBot", value="BelloBot")] +
          [discord.SelectOption(label=profile, value=profile) for profile in Cf.get_profiles(guild_id)])

MAX_PAGE_LENGTH = 4000

def get_remembers_embed(guild_id, profile, page=0):
    remembers = Cf.get_remembers(guild_id)
    if not remembers.get(profile):
        return discord.Embed(
            color=discord.Color.red(),
            title="Ce profil n'a pas de souvenirs",
            description="Ajoutez-en avec le bouton vert en bas"
        )
    remembers = remembers[profile]
    pages = []
    current_page = ""

    for id, remember in remembers.items():
        entry = f"{id} - {remember}\n"
        if len(entry) > MAX_PAGE_LENGTH:
            entry = entry[:MAX_PAGE_LENGTH - 4] + "...\n"
        if len(current_page) + len(entry) > MAX_PAGE_LENGTH:
            pages.append(current_page)
            current_page = ""
        current_page += entry

    if current_page:
        pages.append(current_page)
    if not pages:
        pages = ["Aucun souvenir."]
    page = max(0, min(page, len(pages) - 1))
    embed = discord.Embed(
        title=f"Souvenirs de {profile}",
        color=discord.Color.green(),
        description=pages[page]
    )
    embed.set_footer(
        text=f"Page {page + 1}/{len(pages)} • {len(remembers)} souvenirs"
    )

    return embed

def get_remembers_page_count(remembers):
    if not remembers:
        return 1

    pages = 1
    current_length = 0

    for id, remember in remembers.items():
        entry_length = len(f"{id} - {remember}\n")
        entry_length = min(entry_length, MAX_PAGE_LENGTH)

        if current_length + entry_length > MAX_PAGE_LENGTH:
            pages += 1
            current_length = 0

        current_length += entry_length

    return pages



class Remembers(commands.Cog):
    """
    Permet de gérer les souvenirs du bot, qui sont des messages que le bot n'oubliera pas, comme des règles ou des trucs comme ça
    """
    def __init__(self, bot):
        self.bot = bot

    @guild_only
    @commands.hybrid_command(name="remembers")
    @commands.has_permissions(administrator=True)
    @app_commands.autocomplete(profile=profile_autocomplete)
    async def remembers(self, ctx: commands.Context, profile: str="BelloBot"):
        """
        ADMIN SEULEMENT - Affiche le panel des souvenirs
        :param ctx: Context
        :return:
        """
        config = Cf.get_config(ctx.guild.id)
        if not config["enable_ai"]:
            await ctx.send(embed=discord.Embed(color=discord.Color.red(),
                                               description=f"Désolé, mais l'IA n'est pas activé sur ce serveur !"),
                           ephemeral=True)
            return

        profiles = Cf.get_profiles(ctx.guild.id)
        if not profile in profiles and profile != "BelloBot":
            await ctx.send(f"Aucun profil n'est nommé **{profile}**", ephemeral=True)
            return

        await ctx.send(embed=get_remembers_embed(ctx.guild.id, profile), view=RememberPanel(profile), ephemeral=True)


async def setup(bot):
    await bot.add_cog(Remembers(bot))