import discord
from discord.ext import commands
from discord import app_commands
from bot_package.data import help_message, automatic_message

class HelpGuide(discord.ui.View):
    def __init__(self):
        super().__init__()
        self.page = 0
        self.max_pages = len(help_message)

        self.previous.disabled = self.page == 0
        self.next.disabled = self.page == self.max_pages - 1

    def create_embed(self):
        title, description = list(help_message.items())[self.page]
        embed = discord.Embed(color=discord.Color.green(), title=title, description=description)
        embed.set_footer(text=f"Page {self.page + 1}/{self.max_pages}")
        return embed

    async def update(self, interaction):
        self.previous.disabled = self.page == 0
        self.next.disabled = self.page == self.max_pages - 1
        await interaction.response.edit_message(embed=self.create_embed(), view=self)

    @discord.ui.button(label="Précédent", style=discord.ButtonStyle.secondary)
    async def previous(self, interaction, button):
        self.page -= 1
        await self.update(interaction)

    @discord.ui.button(label="Suivant", style=discord.ButtonStyle.secondary)
    async def next(self, interaction, button):
        self.page += 1
        await self.update(interaction)

class Help(commands.Cog):
    """
    Commande help
    """
    def __init__(self, bot):
        self.bot = bot

    @commands.hybrid_command(name="help")
    async def help(self, ctx: commands.Context, command: str = None):
        """
        Affiche l'aide
        :param ctx: Context
        :param command: Commande à rechercher
        :return:
        """
        bot_commands = self.bot.commands
        names = [cmd.name for cmd in bot_commands]
        if not command in names and command:
            embed = discord.Embed(color=discord.Color.red(), description="Cette commande n'existe pas")
            await ctx.send(embed=embed)
            return

        if command:
            cmd = None
            for cd in bot_commands:
                if cd.name == command:
                    cmd = cd.app_command
                    break

            arguments_str = ""
            for param in cmd.parameters:
                arguments_str += f"- {param.name} : {param.description} {"(non requis)" if not param.required else ""}\n"


            embed = discord.Embed(color=discord.Color.green(), title=f"Aide de la commande /{command}", description=
            f"""
            /{cmd.name} :
            {cmd.description}
            
            Arguments :
            {arguments_str}
""")
            await ctx.send(embed=embed)
            return

        view = HelpGuide()
        embed = view.create_embed()
        await ctx.send(embed=embed, view=view)

    @commands.hybrid_command(name="ping")
    async def ping(self, ctx: commands.Context):
        """
        Dit "Pong !"
        :param ctx: Context
        :return:
        """
        await ctx.send(f"{automatic_message}Pong !")

    @commands.hybrid_command(name="bellobot_info")
    async def bellobot_info(self, ctx: commands.Context):
        """
        Montre les infos du bot
        :param ctx:
        :return:
        """
        embed = discord.Embed(color=discord.Color.green(), title="Infos du bot", description=
        f"""
        Nom : {self.bot.user.name}
        ID : {self.bot.user.id}
        Verison : {self.bot.version}
        Serveurs : {self.bot.guild_count}
""").set_image(url="https://slimepunk.fr/img/BelloBot.png")

        await ctx.send(embed=embed)

async def setup(bot):
    await bot.add_cog(Help(bot))