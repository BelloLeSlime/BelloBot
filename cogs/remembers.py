import discord
from discord.app_commands import guild_only
from discord.ext import commands
import bot_package.custom_func as Cf
from discord import app_commands
from bot_package.data import automatic_message


class RememberCreation(discord.ui.Modal, title="Création d'un remember"):
    def __init__(self, guild_id):
        super().__init__()
        self.content = discord.ui.TextInput(placeholder="Tu es...", style=discord.TextStyle.short)
        self.profile = discord.ui.Select(options=profile_options(guild_id), placeholder="Choisis un profil")
        self.add_item(discord.ui.Label(
          text="Contenu",
          component=self.content
        ))
        self.add_item(discord.ui.Label(
          text="Profil",
          component=self.profile
        ))

    async def on_submit(self, interaction: discord.Interaction):
        content = self.content.value
        profile=self.profile.values[0]

        remembers = Cf.get_remembers(interaction.guild.id)
        if not profile in remembers:
            remembers[profile] = {}
        remembersp = remembers[profile]
        ints = [int(key) for key in remembersp.keys()]
        next_id = max(ints) + 1 if remembersp else 0
        remembersp[next_id] = content
        Cf.set_remembers(interaction.guild.id, remembers)

        await interaction.response.send_message(embed=get_remembers_embed(interaction.guild.id, profile), view=RememberPanel(), ephemeral=True)

class RememberPanel(discord.ui.View):
    def __init__(self, profile):
        super().__init__()
        self.profile = profile

    @discord.ui.button(label="Nouveau remember", style=discord.ButtonStyle.green)
    async def create_alarm(self, interaction: discord.Interaction, item):
        await interaction.response.send_modal(RememberCreation(interaction.guild.id))

    @discord.ui.button(label="Supprimer un remember", style=discord.ButtonStyle.red)
    async def delete_alarm(self, interaction: discord.Interaction, item):
        alarms = Cf.get_alarms(interaction.user.id, interaction.guild.id)
        if alarms == {}:
            await interaction.response.send_message(
            "Vous n'avez pas de remember à supprimer, créez-en une avec le `/remembers` !", ephemeral=True)
            return
        await interaction.response.send_message(
            embed=discord.Embed(color=discord.Color.blue(), description=f"Veuillez choisir un remember à supprimer pour {self.profile}"),
            view=RemoveRemember(interaction.guild.id, self.profile), ephemeral=True)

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

async def profile_autocomplete(interaction: discord.Interaction, current: str):
    return ([app_commands.Choice(name="BelloBot", value="BelloBot")] +
            [app_commands.Choice(name=profile, value=profile) for profile in Cf.get_profiles(interaction.guild.id)])

def profile_options(guild_id):
  return ([discord.SelectOption(label="BelloBot", value="BelloBot")] +
          [discord.SelectOption(label=profile, value=profile) for profile in Cf.get_profiles(guild_id)])

def get_remembers_embed(guild_id, profile):
    remembers = Cf.get_remembers(guild_id)
    if not profile in remembers:
        return discord.Embed(color=discord.Color.red(), title="Ce profil n'a pas de souvenirs", description="Ajoutez-en avec le bouton vert en bas")
    remembers = remembers[profile]
    embed = discord.Embed(title=f"Souvenirs de {profile}", color=discord.Color.green(), description="")
    for id, remember in remembers.items():
        embed.description+=f"{id} - {remember}"
    return embed


class Remembers(commands.Cog):
    """
    Permet de gérer les souvenirs du bot, qui sont des messages que le bot n'oubliera pas, comme des règles ou des trucs comme ça
    """
    def __init__(self, bot):
        self.bot = bot

    @guild_only
    @commands.hybrid_command(name="add_remember")
    @commands.has_permissions(administrator=True)
    @app_commands.autocomplete(profile=profile_autocomplete)
    async def add_remember(self, ctx: commands.Context, message: str, profile: str="BelloBot"):
        """
        ADMIN SEULEMENT - Ajoute un souvenir que le bot n'oubliera pas
        :param ctx: Context
        :param message: Contenu du souvenir
        :param profile: Profil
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

        message = message.replace("\\n", "\n")
        remembers = Cf.get_remembers(ctx.guild.id)
        if not profile in remembers:
            remembers[profile] = {}
        remembersp = remembers[profile]
        ints = [int(key) for key in remembersp.keys()]
        next_id = max(ints) + 1 if remembersp else 0
        remembersp[next_id] = message
        Cf.set_remembers(ctx.guild.id, remembers)
        await ctx.send(f"Votre souvenir \"*{message}*\" a bien été enregistré ! ID : {next_id}", ephemeral=True)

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

    @guild_only
    @commands.hybrid_command(name="delete_remember")
    @commands.has_permissions(administrator=True)
    @app_commands.autocomplete(profile=profile_autocomplete)
    async def delete_remember(self, ctx: commands.Context, id: int, profile: str="BelloBot"):
        """
        ADMIN SEULEMENT - Supprime un souvenir
        :param ctx: Context
        :param id: ID du souvenir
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

        remembers = Cf.get_remembers(ctx.guild.id)
        if not profile in remembers:
            remembers[profile] = {}
        remembersp = remembers[profile]
        if str(id) not in remembersp.keys():
            await ctx.send(f"Vous n'avez pas de souvenir avec l'ID {id}.", ephemeral=True)
            return
        del remembersp[str(id)]
        Cf.set_remembers(ctx.guild.id, remembers)
        await ctx.send(f"Le souvenir {id} supprimé !", ephemeral=True)


async def setup(bot):
    await bot.add_cog(Remembers(bot))