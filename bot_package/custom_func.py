#import stuff
import json
import os
import discord
from discord.ext import commands
from discord.errors import *
from google import genai
from google.genai import types
from google.genai import errors
from bot_package.data import AI_TOKEN, GIPHY_TOKEN, model, system, flamcoin_symbol, config_value_types, automatic_message
import io
import requests
import re
from datetime import datetime, UTC, timedelta
from ddgs import DDGS
from bs4 import BeautifulSoup
import asyncio
from simpleeval import simple_eval
import base64
from random import choices

#------------------------------------------------------------FILE MANAGEMENT

def write_file(message: str, path: str):
    """
    Adds a message to a txt file
    :param message: String message
    :param path: Path to the file
    :return:
    """
    message = message.replace("\n", " ")
    with open(path, "w", encoding="utf-8") as file:
        file.write(message)

def read_file(path: str):
    """
    Reads a txt file
    :param path: Path to the file
    :return:
    """
    with open(path, "r", encoding="utf-8") as file:
        return file.read()

def write_json(data: dict, path: str):
    """
    Writes a json file
    :param data: Dictionary to write
    :param path: Path to the file
    :return:
    """
    with open(path, "w", encoding="utf-8") as file:
        file.write(json.dumps(data, indent=2))

def read_json(path: str):
    """
    Reads a json file
    :param path: Path to da file
    :return:
    """
    try:
        with open(path, "r", encoding="utf-8") as file:
            data = json.loads(file.read())
            return data
    except FileNotFoundError:
        return {}

#------------------------------------------------------------AI STUFF

client = genai.Client(api_key=AI_TOKEN)
async def ask_ai(prompt: str, user: str|None = None, guild: int|None = None, no_memory = False, dm = False, emojis=None, guild_name=None, guild_description=None, bot=None, usernames=None, profile="BelloBot") -> str:
    """
    Uses the Google AI Studio API to ask something to an AI model
    :param prompt: Question to ask
    :param user: User's Display Name for better understanding for the AI
    :param guild: Guild ID to read the message file
    :param no_memory: If the memory is disabled
    :param dm: If the chat is in DMs
    :param emojis: Emojis of the server
    :param guild_name: Name of the server
    :param guild_description: Description of the server
    :param bot: The bot itself
    :param profile: The current profile
    :return:
    """
    if not no_memory:
        if not dm:
            messages = get_messages(bot, guild, profile)
            remembers = get_remembers(guild).get(profile)
            system_str = system
            if remembers:
                for remember in remembers:
                    system_str += " \n" + remembers[remember]
            if guild_name:
                system_str += " \n" + f"Le serveur dans lequel tu es s'appelle {guild_name}."
                if guild_description:
                    system_str += f"\nVoici la description de ce serveur : {guild_description}"
            if emojis is not None:
                system_str += "\n" + "Voici les émojis du serveur : "
                for emoji in emojis:
                    system_str += "\n- " + str(emoji)
            if usernames:
                system_str += f"\nVoici la liste des gens sur le serveur (les plus actifs), ainsi que leurs ID si tu veux les ping :"
                for id,username in usernames.items():
                    system_str+="\n -"+username+" : "+id


            chat = client.chats.create(
                model=model,
                history=messages,
                config=types.GenerateContentConfig(
                    system_instruction=system_str
                )
            )

            response = chat.send_message(prompt)
            answer = response.text
            return answer
        else:
            messages = get_dm(bot, guild)
            system_str = system

            chat = client.chats.create(
                model=model,
                history=messages,
                config=types.GenerateContentConfig(
                    system_instruction=system_str
                )
            )

            response = chat.send_message(prompt)
            answer = response.text
            return answer

    else:
        chat = client.chats.create(
            model=model,
        )

        response = chat.send_message(prompt)
        answer = response.text
        return answer

#------------------------------------------------------------CHECKS

def check_config(config):
    for expected_key in config_value_types:
        if not expected_key in config:
            config[expected_key] = read_json("files/config/default_config.json")[expected_key]
    return config

async def check_level_up(bot, user, guild):
    config = get_config(guild.id)
    if not config["enable_xp"]:
        return

    user_data = get_user_data(user.id, guild.id)
    user_data["xp"] += int(5 * user_data["mult_xp"])
    user_data["money"] += int(10 * user_data["mult_money"])

    # checks if the xp has reached the xp goal
    leveluped = False
    xp_goal = user_data["level"] ** 2 *2 +12  # xp goal formula
    levelup = user_data["xp"] >= xp_goal
    money_bonus = 0
    while levelup:  # level ups until the xp is less than the xp goal
        leveluped = True
        user_data["xp"] -= xp_goal
        user_data["level"] += 1
        money_bonus += user_data["level"] ** 2 *4 +14

        xp_goal = user_data["level"]  ** 2 *2 +12
        levelup = user_data["xp"] >= xp_goal

    user_data["money"] += money_bonus
    set_user_data(user.id, guild.id, user_data)

    if leveluped:  # send the level up message
        embed = discord.Embed(color=discord.Color.green(), title="Passage de niveau !",
                              description=f"GG à {user.mention} pour avoir passé le niveau {user_data["level"]} !🔥 Tu gagnes {money_bonus}{flamcoin_symbol} 🫰💰🪙 Continue de gagner des niveaux..." if user != bot.user else f"GG à moi (BelloBot) pour avoir passé le niveau {user_data["level"]} ! 🔥 Je gagne {money_bonus}{flamcoin_symbol} 🫰💰🪙")
        config = get_config(guild.id)
        if config["xp_channel"]:
            channel = await guild.fetch_channel(config["xp_channel"])
        else:
            channel = guild.text_channels[0]
        try:
            await channel.send(f"{automatic_message}{user.mention}", embed=embed)
        except Forbidden:
            try:
                guild.text_channels[0].send(f"{automatic_message}{user.mention}", embed=embed)
            except Forbidden:
                pass

#------------------------------------------------------------GET AND SET DATA

def get_known_webhooks(guild_id):
    profiles = get_profiles(guild_id)
    webhooks = {}
    wh = []
    for profile in profiles:
        for webhook in profiles[profile]["webhook_id"].values():
            wh.append(webhook)
        webhooks[profiles[profile]["main_webhook_id"]] = wh
    return webhooks

def get_global_config():
    return read_json("configuration.json")

def get_user_data(user_id, guild_id):
    webhooks = get_known_webhooks(guild_id)
    for profile, wh in webhooks.items():
        if user_id in wh:
            user_id = profile
    if not str(guild_id) in os.listdir("./files/user_info/"):
        os.makedirs(f"./files/user_info/{guild_id}/", exist_ok=True)
    if not str(user_id) + ".json" in os.listdir(f"files/user_info/{guild_id}/"):
        write_json(read_json("files/user_info/default.json"),
                   f"files/user_info/{guild_id}/{user_id}.json")
    user_data = read_json(f"files/user_info/{guild_id}/{user_id}.json")
    default = read_json(f"files/user_info/default.json")
    for key, default_value in default.items():
        if not key in user_data:
            user_data[key] = default_value
    return user_data

def set_user_data(user_id, guild_id, data):
    webhooks = get_known_webhooks(guild_id)
    for profile, wh in webhooks.items():
        if user_id in wh:
            user_id = profile
    write_json(data, f"files/user_info/{guild_id}/{user_id}.json")

def get_config(guild_id):
    if not str(guild_id) + ".json" in os.listdir(f"./files/config/"):
        write_json(read_json(f"files/config/default_config.json"), f"files/config/{guild_id}.json")
    config = read_json(f"files/config/{guild_id}.json")
    return check_config(config)

def set_config(guild_id, data):
    write_json(data, f"files/config/{guild_id}.json")

def get_alarms(user_id, guild_id):
    if not str(guild_id) in os.listdir(f"./files/alarms/"):
        os.makedirs(f"./files/alarms/{guild_id}/", exist_ok=True)
    if not str(user_id) + ".json" in os.listdir(f"files/alarms/{guild_id}/"):
        write_json({}, f"files/alarms/{guild_id}/{user_id}.json")
    return read_json(f"files/alarms/{guild_id}/{user_id}.json")

def set_alarms(user_id, guild_id, data):
    write_json(data, f"files/alarms/{guild_id}/{user_id}.json")

def get_remembers(guild_id):
    if not str(guild_id) + ".json" in os.listdir(f"./files/remembers/"):
        write_json({}, f"files/remembers/{guild_id}.json")
    return read_json(f"files/remembers/{guild_id}.json")

def set_remembers(guild_id, data):
    write_json(data, f"files/remembers/{guild_id}.json")

def get_profiles(guild_id):
    if not str(guild_id)+".json" in os.listdir(f"./files/profiles/"):
        write_json({}, f"files/profiles/{guild_id}.json")
    return read_json(f"files/profiles/{guild_id}.json")

def set_profiles(guild_id, data):
    write_json(data, f"files/profiles/{guild_id}.json")

def get_slime_list():
    return read_json("files/slime_list.json")

def get_slime_per_rank():
    return read_json("files/slime_per_rank.json")

def get_slimania_inventory(user_id, guild_id):
    if not str(guild_id) in os.listdir(f"./files/slimania_inventory/"):
        os.makedirs(f"./files/slimania_inventory/{guild_id}/", exist_ok=True)
    if not str(user_id) + ".json" in os.listdir(f"files/slimania_inventory/{guild_id}/"):
        write_json({
            "last_roll": 0,
            "inventory": {}
        },
            f"files/slimania_inventory/{guild_id}/{user_id}.json")
    return read_json(f"files/slimania_inventory/{guild_id}/{user_id}.json")

def set_slimania_inventory(user_id, guild_id, data):
    write_json(data, f"files/slimania_inventory/{guild_id}/{user_id}.json")

def get_username(user_id):
    usernames = read_json(f"files/usernames.json")
    return usernames.get(str(user_id))

def get_messages(bot, guild_id, profile="BelloBot"):
    if not str(guild_id)+".json" in os.listdir(f"./files/messages/"):
        write_json({"messages": []}, f"files/messages/{guild_id}.json")
    messages = []
    msgs = read_json(f"files/messages/{guild_id}.json")
    for msg in msgs["messages"]:
        author = msg["author"]
        content = msg["content"]
        channel = msg["channel"]
        time = msg["time"]
        if isinstance(author, str):
            author = int(author.removesuffix(profile))
        webhooks = get_known_webhooks(guild_id)
        if profile != "BelloBot":
            role = "user"
            main_webhook_id = get_profiles(guild_id)[profile]["main_webhook_id"]
            for prfl, wh in webhooks.items():
                if author in wh and prfl==main_webhook_id:
                    role = "model"
                    break
        else:
            role = "model" if author == bot.user.id else "user"
        if role == "user":
            username = get_username(author)
            if username is None:
                username = f"User {author}"
            messages.append({"role": "user", "parts": [{"text": f"({username} dans {channel} à {datetime.fromisoformat(time).__format__("%d/%m/%Y %H:%M:%S")}) {content}"}]})
        else:
            messages.append({"role": "model", "parts": [{"text": content}]})
    max_messages = read_json(f"files/config/{guild_id}.json")["max_messages_in_memory"]
    messages = messages[-max_messages:]
    return messages

def add_message(guild_id, author, content, channel, time, dm=False):
    webhooks = get_known_webhooks(guild_id)
    for profile, wh in webhooks.items():
        if author in wh:
            author = profile
    if not dm:
        messages = read_json(f"files/messages/{guild_id}.json")
        messages["messages"].append({"author": author, "content": content, "channel": channel, "time": time})
        write_json(messages, f"files/messages/{guild_id}.json")
    else:
        messages = read_json(f"files/dms/{guild_id}.json")
        messages["messages"].append({"author": author, "content": content, "channel": channel, "time": time})
        write_json(messages, f"files/dms/{guild_id}.json")

def get_dm(bot, user_id: int):
    messages = []
    msgs = read_json(f"files/dms/{user_id}.json")
    for msg in msgs["messages"]:
        author = msg["author"]
        content = msg["content"]
        channel = msg["channel"]
        time = msg["time"]
        if author == bot.user.id:
            messages.append({"role": "model", "parts": [{"text": content}]})
        else:
            username = get_username(author)
            messages.append({"role": "user", "parts": [{"text": str(
                {"author": username + (f" (id: {author})" if isinstance(author, int) else ""), "content": content,
                 "channel": channel, "time": datetime.fromisoformat(time).__format__("%d/%m/%Y %H:%M:%S")})}]})
    messages = messages[-50:]
    return messages

def get_shop(guild_id):
    if not str(guild_id) + ".json" in os.listdir(f"./files/shop/"):
        write_json(read_json(f"files/shop/default.json"), f"files/shop/{guild_id}.json")
    shop = read_json(f"files/shop/{guild_id}.json")
    for item in shop.values():
        if not "buyable" in item:
            item["buyable"] = True
        if not "usable" in item:
            item["usable"] = True
    return shop

def set_shop(guild_id, data):
    write_json(data, f"files/shop/{guild_id}.json")

def get_counting(guild_id):
    if not str(guild_id) + ".json" in os.listdir(f"./files/counting/"):
        write_json(read_json(f"files/counting/default.json"), f"files/counting/{guild_id}.json")
    return read_json(f"files/counting/{guild_id}.json")

def set_counting(guild_id, data):
    write_json(data, f"files/counting/{guild_id}.json")

def get_ai_ignore(guild_id):
    if not str(guild_id) + ".json" in os.listdir(f"./files/ai_ignore/"):
        write_json({"channels": []}, f"files/ai_ignore/{guild_id}.json")
    return read_json(f"files/ai_ignore/{guild_id}.json")

def set_ai_ignore(guild_id, data):
    write_json(data, f"files/ai_ignore/{guild_id}.json")

def get_quests(guild_id):
    if not str(guild_id) + ".json" in os.listdir(f"./files/quests/"):
        write_json({}, f"files/quests/{guild_id}.json")
    return read_json(f"files/quests/{guild_id}.json")

def set_quests(guild_id, data):
    write_json(data, f"files/quests/{guild_id}.json")

def get_bets(guild_id):
    if not str(guild_id) + ".json" in os.listdir(f"./files/bets/"):
        write_json({}, f"files/bets/{guild_id}.json")
    return read_json(f"files/bets/{guild_id}.json")

def set_bets(guild_id, data):
    write_json(data, f"files/bets/{guild_id}.json")

def get_craft(guild_id):
    if not str(guild_id) + ".json" in os.listdir(f"./files/craft/"):
        write_json({}, f"files/craft/{guild_id}.json")
    return read_json(f"files/craft/{guild_id}.json")

def set_craft(guild_id, data):
    write_json(data, f"files/craft/{guild_id}.json")

def get_gather(guild_id):
    if not str(guild_id) + ".json" in os.listdir(f"./files/gather/"):
        write_json({}, f"files/gather/{guild_id}.json")
    return read_json(f"files/gather/{guild_id}.json")

def set_gather(guild_id, data):
    write_json(data, f"files/gather/{guild_id}.json")

def get_nations(guild_id):
    if not str(guild_id) + ".json" in os.listdir(f"./files/nation/"):
        write_json({}, f"files/nation/{guild_id}.json")
    return read_json(f"files/nation/{guild_id}.json")

def set_nations(guild_id, data):
    write_json(data, f"files/nation/{guild_id}.json")

def get_nation(nation_id, guild_id):
    return get_nations(guild_id).get(nation_id)

def set_nation(nation_id, guild_id, data):
    nations = get_nations(guild_id)
    nations[nation_id] = data
    set_nations(guild_id, nations)

#------------------------------------------------------------MISC

async def send_image(ctx: commands.Context, image, text=""):
    """
    Sends an image
    :param ctx:
    :param image:
    :param text:
    :return:
    """
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    buffer.seek(0)

    file = discord.File(fp=buffer, filename="image.png")
    await ctx.send(text, file=file)

def get_gif(query):
    """
    Researches a gif on Giphy
    :param query: Key word for the search
    :return:
    """
    url = "https://api.giphy.com/v1/gifs/search"

    params = {
        "api_key": GIPHY_TOKEN,
        "q": query,
        "limit": 1
    }

    r = requests.get(url, params=params).json()

    if not r["data"]:
        return None

    return r["data"][0]["images"]["original"]["url"]

def search(query: str):
    """
    Researches links in DuckDuckGo
    :param query: Key word for the search
    :return:
    """
    urls = ""
    for i in range(5):
        urls = ""
        with DDGS() as ddgs:
            results = ddgs.text(query, max_results=5)

            for r in results:
                urls += r["href"] + "\n"
        if urls :
            break

    if urls:
        return f"Résultat de la recherche (5 liens les plus pertinents) : \n{urls}"
    else:
        return "Erreur lors de la recherche. Essayez de réaranger un peu les mots clés (DuckDuckGo a du mal)"

def surf(url):
    """
    Get the web page from an URL
    :param url: Web page's URL
    :return:
    """
    try:
        headers = {
            "User-Agent": "Mozilla/5.0"
        }

        response = requests.get(url, headers=headers, timeout=10)
        response.raise_for_status()

        soup = BeautifulSoup(response.text, "html.parser")

        # Supprime les éléments non visibles
        for tag in soup(["script", "style", "noscript"]):
            tag.decompose()

        text = soup.get_text(separator="\n", strip=True)

        return "Résultat du surf : " + text
    except:
        return "Résultat du surf : Erreur lors du surf. Peut être URL non valide ou inexistante ?"

async def parse_text(bot, text, message, dm, profile):
    """
    Executes the AI's commands, such as /gif or /search
    :param text:
    :param message:
    :param dm:
    :return:
    """

    if "/ignore" in text:
        return None

    # gif
    pattern = r'/gif\s*"([^"]+)"'

    matches = re.findall(pattern, text)

    for m in matches:
        gif = get_gif(m) #get the GIF

        if gif:
            text = text.replace(f'/gif "{m}"', gif)

    #search
    pattern = r'/search\s*"([^"]+)"'
    matches = re.findall(pattern, text)

    for m in matches:
        results = search(m) #search
        ai_answer = await ask_ai(results, message.author.display_name, message.guild.id, dm=dm, bot=bot, profile=profile) #ask the ai what to do / say now he has got the links
        add_message(message.guild.id, 0, results, message.channel.name, datetime.now().isoformat(), dm)
        add_message(message.guild.id, bot.user.id, ai_answer, message.channel.name, datetime.now().isoformat(), dm)
        text = ai_answer
        text = await parse_text(bot, text, message, dm, profile)

    #surf
    pattern = r'/surf\s*"([^"]+)"'
    matches = re.findall(pattern, text)

    for m in matches:
        page = surf(m) #get the page
        ai_answer = await ask_ai(page, message.author.display_name, message.guild.id, dm=dm, bot=bot, profile=profile) #ask the ai what to do / say now he has got the page
        add_message(message.guild.id, 0, page, message.channel.name, datetime.now().isoformat(), dm)
        add_message(message.guild.id, bot.user.id, ai_answer, message.channel.name, datetime.now().isoformat(), dm)
        text = ai_answer
        text = await parse_text(bot, text, message, dm, profile)

    return text

async def warn_no_more_credits(message = None, ctx = None):
    """
    This code is executed when the bot doesnt have credits anymore
    :param message: Message (if the user was typing to the bot)
    :param ctx: Context (if the user was using a command)
    :return:
    """
    embed = discord.Embed(color=discord.Color.red(), title="Plus de crédits !", description="Le bot n'a plus de crédits pour remplir pleinement ses fonctions IA. Il y en aura de nouveau demain. Désolé !")
    if message:
        await message.reply(embed=embed)
    elif ctx:
        await ctx.send(embed=embed)

async def send_as_profile(name, pp_url, guild_id: int, content, embed=None, bot: commands.Bot=None, channel_id=None):
    profiles = get_profiles(guild_id)
    profile = profiles[name]

    try:
        webhook_id = int(profile["webhook_id"][str(channel_id)])
    except KeyError:
        webhook_id = [int(profile["webhook_id"][webhook]) for webhook in profile["webhook_id"]][0]

    webhook = await bot.fetch_webhook(webhook_id)

    await webhook.send(
        content=content,
        embed=embed,
        username=name,
        avatar_url=pp_url
    )

async def get_active_profiles(bot, message: discord.Message) -> list[str]:
    profiles = get_profiles(message.guild.id)
    active_profiles = []
    webhooks=get_known_webhooks(message.guild.id)
    if message.author.id in [bot.user.id] + list(webhooks.values()):
        return []

    for name, data in profiles.items():
        keyword = data.get("keyword")

        if keyword and keyword.lower() in message.content.lower():
            active_profiles.append(name)

    if bot.user.mention in message.content:
        active_profiles.append("BelloBot")

    if message.reference and message.reference.message_id:
        replied_message = (
            message.reference.resolved
            if isinstance(
                message.reference.resolved,
                discord.Message
            )
            else await message.channel.fetch_message(
                message.reference.message_id
            )
        )
        if replied_message.author == bot.user and not "BelloBot" in active_profiles:
            active_profiles.append("BelloBot")
        if replied_message.webhook_id is not None:
            for name, data in profiles.items():
                if data.get("webhook_id")[str(message.channel.id)] == replied_message.webhook_id and not name in active_profiles:
                    active_profiles.append(name)

    return active_profiles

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

def update_unlocked_recipes(user_id, guild_id):
    user_data = get_user_data(user_id, guild_id)
    craft = get_craft(guild_id)
    for recipe_id, recipe in craft.items():
        if recipe_id in user_data["unlocked_recipes"]:
            continue
        for item_id in recipe["input"].keys():
            if item_id in user_data["items"]:
                user_data["unlocked_recipes"].append(recipe_id)
                set_user_data(user_id, guild_id, user_data)
                break

#------------------------------------------------------------ON MESSAGE PROCESS

async def ai_process(bot: commands.Bot, message: discord.Message):
    """
    The AI part of the on_message function
    :param bot: The bot itself
    :param message: The user's message
    :return:
    """

    if message.content.startswith(automatic_message) or (message.content == "" and not message.attachments):
        return

    config = get_config(message.guild.id)
    if not config["enable_ai"]:
        return

    ai_ignore = get_ai_ignore(message.guild.id)
    if message.channel.id in ai_ignore["channels"]:
        return

    if not "usernames.json" in os.listdir("./files/"):
        write_json({}, "files/usernames.json")
    usernames = read_json("files/usernames.json")
    usernames[str(message.author.id)] = message.author.display_name
    write_json(usernames, "files/usernames.json")

    content = message.content

    for attachement in message.attachments:
        if attachement.content_type.split("/")[0] == "image":
            try:
                bytes = await attachement.read()
                interaction = client.interactions.create(
                    model=model,
                    input=[
                        {"type": "text",
                         "text": f"Décris cette image avec précision. Voici le nom du fichier : {attachement.filename}"},
                        {"type": "image", "data": base64.b64encode(bytes).decode("utf-8"),
                         "mime_type": attachement.content_type}
                    ]
                )
                content += f"(fichier ajouté : {attachement.filename}. {interaction.output_text})"
            except Exception as e:
                content += f"(fichier ajouté : {attachement.filename}. Erreur lors de l'ouverture du fichier : {e}"
        else:
            content += f"(fichier ajouté : {attachement.filename}. tu n'a pas pu l'ouvrir, car ce n'est pas une image.)"

    active_profiles = await get_active_profiles(bot, message)
    should_respond = (message.author != bot.user or not message.webhook_id) and active_profiles
    if should_respond:
        profiles = get_profiles(message.guild.id)
        for i, profile in enumerate(active_profiles):
            try:
                async with message.channel.typing():
                    answer = await ask_ai(
                        f"({message.author.display_name} dans {message.channel.name} à {datetime.now().strftime("%d/%m/%Y/ %H:%M:%S")}) {content}",
                        message.author.display_name,
                        message.guild.id,
                        emojis=await message.guild.fetch_emojis(),
                        guild_name=message.guild.name,
                        guild_description=message.guild.description,
                        bot=bot,
                        usernames=usernames,
                        profile=profile
                    )
                    to_send = await parse_text(
                        bot,
                        answer,
                        message,
                        False,
                        profile
                    )
                    if i == len(active_profiles) - 1:
                        add_message(
                            message.guild.id,
                            message.author.id,
                            content,
                            message.channel.name,
                            datetime.now().isoformat()
                        )
                    if to_send is None:
                        continue
                    if profile == "BelloBot":
                        await message.reply(to_send)
                    else:
                        profile_data = profiles[profile]
                        await send_as_profile(
                            name=profile,
                            pp_url=profile_data["pp_url"],
                            guild_id=message.guild.id,
                            content=to_send,
                            bot=bot,
                            channel_id=message.channel.id,
                        )
            except errors.ServerError:
                add_message(
                    message.guild.id,
                    message.author.id,
                    content,
                    message.channel.name,
                    datetime.now().isoformat()
                )
                await message.channel.send(
                    f"{automatic_message}Désolé, mais le serveur de Google peine "
                    "en ce moment, ou il n'y a plus de crédits. "
                    "Veuillez réessayer plus tard !"
                )
    else:
        add_message(
            message.guild.id,
            message.author.id,
            content,
            message.channel.name,
            datetime.now().isoformat()
        )

async def xp_process(bot, message):
        """
        The XP and money part of the on_message function
        :param bot: The bot itself
        :param message: The user's message
        :return:
        """
        config = get_config(message.guild.id)
        if not config["enable_xp"]:
            return

        user = message.author
        guild = message.guild
        user_data = get_user_data(user.id, guild.id)
        user_data["xp"] += int(5 * user_data["mult_xp"])
        user_data["money"] += int(10 * user_data["mult_money"])

        set_user_data(user.id, guild.id, user_data)

        await check_level_up(bot, message.author, message.guild)

async def polls_process(bot, message):
    """
    The polls part of the on_message function, executed when a poll is created
    :param message: Message
    :return:
    """

    config = get_config(message.guild.id)
    if not config["enable_ai"]:
        return

    if message.poll:
        poll = message.poll
        title = poll.question
        answers = poll.answers

        prompt = f"Un nouveau sondage a été publié par {message.author.display_name} : {title} \n Tu as le choix entre : \n"
        for answer in answers:
            prompt += f"-{answer.id} : {answer.emoji if answer.emoji else ""} {answer.text}\n"
        prompt += f"{"Le sondage autorise plusieurs réponse." if poll.multiple else "Le sondage n'autorise qu'une seule réponse."} Décris le pour et le contre de chaque réponse, et dit ton opinion en te basant sur tes souvenirs et ta raison, et emmet un avis objectif de la question, sauf si cette dernière est tout sauf objectif bien entendu, et ne dépasse SURTOUT PAS les 2000 caractères (fait court sur ta réflexion en gros)."

        try:
            thread: discord.Thread = await message.create_thread(
                name=f"📊 Discussion : {poll.question}",
                auto_archive_duration=1440
            )
        except discord.HTTPException: #the thread name is too long
            thread: discord.Thread = await message.create_thread(
                name=f"📊 Discussion",
                auto_archive_duration=1440
            )

        add_message(message.guild.id, message.author.id, prompt, message.channel.name, datetime.now().isoformat())

        ai_answer = await ask_ai(prompt, message.author.display_name, message.guild.id, bot=bot)
        try:
            await thread.send(ai_answer)
        except discord.HTTPException:
            await thread.send(ai_answer[:1975] + "... <message trop long>")

async def dm_process(bot, message: discord.Message):
    """
    Executed if the message comes from DM
    :param bot: The bot itself
    :param message: Message
    :return:
    """
    if message.content.startswith(automatic_message) or message.content == "":
        return

    if message.author == bot.user:
        return

    if not os.path.exists(f"files/dms/{message.author.id}.json"):
        write_json({"messages": []}, f"files/dms/{message.author.id}.json")

    content = message.content

    for attachement in message.attachments:
        if attachement.content_type.split("/")[0] == "image":
            try:
                bytes = await attachement.read()
                interaction = client.interactions.create(
                    model=model,
                    input=[
                        {"type": "text", "text": f"Décris cette image avec précision. Voici le nom du fichier : {attachement.filename}"},
                        {"type": "image", "data": base64.b64encode(bytes).decode("utf-8"), "mime_type": attachement.content_type}
                    ]
                )
                content += f"(fichier ajouté : {attachement.filename}. {interaction.output_text})"
            except Exception as e:
                content += f"(fichier ajouté : {attachement.filename}. Erreur lors de l'ouverture du fichier : {e}"
        else:
            content += f"(fichier ajouté : {attachement.filename}. tu n'a pas pu l'ouvrir, car ce n'est pas une image.)"

    try:
        async with message.channel.typing():
            answer = await ask_ai(
                f"({message.author.display_name} dans un MP à {datetime.now().strftime("%d/%m/%Y/ %H:%M:%S")}) {content}",
                message.author.display_name,
                message.author.id,
                dm=True,
                bot=bot
            )
            to_send = await parse_text(
                bot,
                answer,
                message,
                True,
                "BelloBot"
            )
            add_message(
                message.author.id,
                message.author.id,
                content,
                "MP",
                datetime.now().isoformat(),
                dm=True
            )
            await message.reply(to_send)
    except errors.ServerError:
        add_message(
            message.author.id,
            message.author.id,
            content,
            "MP",
            datetime.now().isoformat(),
            dm=True
        )
        await message.channel.send(
            f"{automatic_message}Désolé, mais le serveur de Google peine "
            "en ce moment, ou il n'y a plus de crédits. "
            "Veuillez réessayer plus tard !"
        )

async def counting_process(bot, message: discord.Message):
    if message.author == bot.user:
        return

    config = get_config(message.guild.id)
    counting_channel = config["counting_channel"]

    if message.channel.id == counting_channel:
        counting_config = get_counting(message.guild.id)

        try:
            msg = message.content if not counting_config["maths_mode"] else str(simple_eval(message.content))
        except:
            msg = message.content

        if msg.isdigit():
            user_id = message.author.id
            if user_id == counting_config["last_talked"] and not counting_config["allow_same_user_twice"]:
                if counting_config["reset_at_error"]:
                    await message.add_reaction(counting_config["failed_reaction_emoji"])
                    embed = discord.Embed(color=discord.Color.red(), description=f"Désolé, mais vous ne pouvez pas compter deux fois d'affilée ! Retour à zéro")
                    reply = await message.reply(embed=embed)
                    counting_config["number"] = 0
                    counting_config["last_talked"] = None
                    if counting_config["delete_errors"]:
                        await asyncio.sleep(3)
                        await message.delete()
                        await reply.delete()
                else:
                    await message.add_reaction(counting_config["warning_reaction_emoji"])
                    embed = discord.Embed(color=discord.Color.orange(),
                                          description=f"Attention, vous ne pouvez pas compter deux fois d'affilée !")
                    reply = await message.reply(embed=embed)
                    if counting_config["delete_errors"]:
                        await asyncio.sleep(3)
                        await message.delete()
                        await reply.delete()

            else:
                if int(msg) == counting_config["number"] + 1:
                    await message.add_reaction(counting_config["reaction_emoji"])
                    counting_config["number"] += 1
                    if counting_config["number"] > counting_config["high_score"]:
                        counting_config["high_score"] = counting_config["number"]
                    nbr = int(msg)
                    user_data = get_user_data(message.author.id, message.guild.id)
                    user_data["xp"] += 10000 if (nbr % 10000 == 0) else 3000 if (nbr % 5000 == 0) else 1000 if (nbr % 1000 == 0) else 500 if (nbr % 500 == 0) else 250 if (nbr % 100 == 0) else 100 if (nbr % 50 == 0) else 5
                    set_user_data(message.author.id, message.guild.id, user_data)

                else:
                    if counting_config["reset_at_error"]:
                        await message.add_reaction(counting_config["failed_reaction_emoji"])
                        embed = discord.Embed(color=discord.Color.red(),
                                              description=f"Désolé, mais {counting_config["number"]} + 1 n'est pas égal à {msg} ! (incroyable oui je sais) Retour à zéro")
                        reply = await message.reply(embed=embed)
                        counting_config["number"] = 0
                        counting_config["last_talked"] = None
                        if counting_config["delete_errors"]:
                            await asyncio.sleep(3)
                            await message.delete()
                            await reply.delete()
                    else:
                        await message.add_reaction(counting_config["warning_reaction_emoji"])
                        embed = discord.Embed(color=discord.Color.orange(),
                                              description=f"Attention, {counting_config["number"]} + 1 n'est pas égal à {msg} ! (incroyable oui je sais)")
                        reply = await message.reply(embed=embed)
                        if counting_config["delete_errors"]:
                            await asyncio.sleep(3)
                            await message.delete()
                            await reply.delete()

            counting_config["last_talked"] = user_id

        else:
            if not counting_config["chat_allowed"]:
                if counting_config["reset_at_error"]:
                    await message.add_reaction(counting_config["failed_reaction_emoji"])
                    embed = discord.Embed(color=discord.Color.red(), description=f"Désolé, mais vous ne pouvez pas parler ici ! Retour à zéro")
                    reply = await message.reply(embed=embed)
                    counting_config["number"] = 0
                    counting_config["last_talked"] = None
                    if counting_config["delete_errors"]:
                        await asyncio.sleep(3)
                        await message.delete()
                        await reply.delete()
                else:
                    await message.add_reaction(counting_config["warning_reaction_emoji"])
                    embed = discord.Embed(color=discord.Color.red(),
                                          description=f"Attention, vous ne pouvez pas parler ici !")
                    reply = await message.reply(embed=embed)
                    if counting_config["delete_errors"]:
                        await asyncio.sleep(3)
                        await message.delete()
                        await reply.delete()

        set_counting(message.guild.id, counting_config)

async def quests_process(bot, message: discord.Message):
    if message.author == bot.user:
        return

    config = get_config(message.guild.id)
    if config["quests_channel"] != None:
        if isinstance(message.channel, discord.Thread):
            if isinstance(message.channel.parent, discord.ForumChannel):
                if message.channel.parent.id == config["quests_channel"]:
                    quests = get_quests(message.guild.id)
                    if str(message.channel.id) in  quests:
                        quest = quests[str(message.channel.id)]
                        if message.author.id in quest["validations"]:
                            reply = await message.reply("Désolé, mais vous avez déjà validé votre quête !")
                            await asyncio.sleep(3)
                            await message.delete()
                            await reply.delete()
                            return
                        if message.attachments or "https://" in message.content or "http://" in message.content:
                            await message.add_reaction("✅")
                            quest["validations"].append(message.author.id)
                            user_data = get_user_data(message.author.id, message.guild.id)
                            user_data["xp"] += quest["xp"]
                            user_data["money"] += quest["money"]
                            set_user_data(message.author.id, message.guild.id, user_data)
                            await check_level_up(bot, message.author, message.guild)
                            set_quests(message.guild.id, quests)
                        else:
                            reply = await message.reply("Veuillez indiquer un fichier ou un lien.")
                            await asyncio.sleep(3)
                            await message.delete()
                            await reply.delete()

#------------------------------------------------------------ON MESSAGE EDIT PROCESS

async def edit_counting_process(bot, before: discord.Message, after: discord.Message):
    if after.author == bot.user:
        return

    config = get_config(after.guild.id)
    counting_channel = config["counting_channel"]

    if after.channel.id == counting_channel:
        counting_config = get_counting(after.guild.id)
        if counting_config["warn_at_modified_message"] and before.content.isdigit() and int(before.content) == counting_config["number"]:
            await after.reply(f"ATTENTION, {after.author.mention} a modifié son message de **{before.content}** à **{after.content}**. Le prochain nombre est **{counting_config["number"] + 1}**.")

async def edit_ai_process(bot, before: discord.Message, after: discord.Message):
    config = get_config(after.guild.id)
    if not config["enable_ai"]:
        return

    ai_ignore = get_ai_ignore(after.guild.id)
    if after.channel.id in ai_ignore["channels"]:
        return

    if not str(after.guild.id) + ".json" in os.listdir("./files/messages/"):
        return

    messages = read_json(f"files/messages/{after.guild.id}.json")
    message = None
    for msg in messages["messages"]:
        if msg["author"] == before.author.id and msg["content"] == before.content and msg["channel"] == before.channel.name:
            message = msg
            break
    if message:
        message["content"] = after.content
        write_json(messages, f"files/messages/{after.guild.id}.json")

async def edit_dm_process(bot, before: discord.Message, after: discord.Message):
    if not str(after.author.id) + ".json" in os.listdir("./files/dms/"):
        return

    messages = read_json(f"files/dms/{after.author.id}.json")
    message = None
    for msg in messages["messages"]:
        if msg["author"] == before.author.id and msg["content"] == before.content:
            message = msg
            break
    if message:
        message["content"] = after.content
        write_json(messages, f"files/dms/{after.author.id}.json")

#------------------------------------------------------------ON MESSAGE DELETE PROCESS

async def delete_counting_process(bot, message: discord.Message):
    if message.author == bot.user:
        return

    config = get_config(message.guild.id)
    counting_channel = config["counting_channel"]

    if message.channel.id == counting_channel:
        counting_config = get_counting(message.guild.id)
        if counting_config["warn_at_deleted_message"] and message.content.isdigit() and int(message.content) == counting_config["number"]:
            channel = await message.guild.fetch_channel(counting_channel)
            await channel.send(
                f"{automatic_message}ATTENTION, {message.author.mention} a supprimé son message **{message.content}**. Le prochain nombre est **{counting_config["number"] + 1}**.")

async def delete_ai_process(bot, message: discord.Message):
    config = get_config(message.guild.id)
    if not config["enable_ai"]:
        return

    ai_ignore = get_ai_ignore(message.guild.id)
    if message.channel.id in ai_ignore["channels"]:
        return

    if not str(message.guild.id) + ".json" in os.listdir("./files/messages/"):
        return

    messages = read_json(f"files/messages/{message.guild.id}.json")
    for msg in messages["messages"]:
        if msg["author"] == message.author.id and msg["content"] == message.content and msg["channel"] == message.channel.name:
            messages["messages"].remove(msg)
            break
    write_json(messages, f"files/messages/{message.guild.id}.json")

async def delete_dm_process(bot, message: discord.Message):
    if not str(message.author.id) + ".json" in os.listdir("./files/dms/"):
        return

    messages = read_json(f"files/dms/{message.author.id}.json")
    for msg in messages["messages"]:
        if msg["author"] == message.author.id and msg["content"] == message.content:
            messages["messages"].remove(msg)
            break
    write_json(messages, f"files/dms/{message.author.id}.json")

#------------------------------------------------------------ON MESSAGE FUNCTIONS

async def on_message(bot, message: discord.Message):
    if message.guild is None:
        await dm_process(bot, message) #if the message comes from a DM
        return

    await ai_process(bot, message) #asks something to the AI if mentionned

    await counting_process(bot, message)  # counts

    await xp_process(bot, message) #adds XP and money to the user and eventualy level up

    await polls_process(bot, message) #answers to polls

    await quests_process(bot, message)

async def on_message_edit(bot, before: discord.Message, after: discord.Message):
    if after.guild:
        await edit_counting_process(bot, before, after)
        await edit_ai_process(bot, before, after)
    else:
        await edit_dm_process(bot, before, after)

async def on_message_delete(bot, message: discord.Message):
    if message.guild:
        await delete_counting_process(bot, message)
        await delete_ai_process(bot, message)
    else:
        await delete_dm_process(bot, message)

#------------------------------------------------------------CHECK LOOP

async def check_loop(bot):
    await check_alarm(bot)
    await check_effect_expiration(bot)
    await check_crafts(bot)
    await check_gather(bot)
    await check_nation_automation(bot)

async def check_alarm(bot):
    """
    Checks if any alarm is set to now
    :param bot: The bot itself
    :return:
    """

    for alarm_guild_id in os.listdir("files/alarms/"):
        if alarm_guild_id == ".gitignore":
            continue

        config = get_config(alarm_guild_id)
        if not config["enable_alarm"] or not config["alarm_channel"]:
            continue

        for alarm_user_id in os.listdir(f"files/alarms/{alarm_guild_id}/"):
            alarm_user_id = alarm_user_id.removesuffix(".json")
            alarms = get_alarms(alarm_user_id, alarm_guild_id)
            for alarm_id in alarms:
                alarm = alarms[alarm_id]
                day = datetime.now().weekday()
                if (day in alarm["days"] or alarm["one_shot"]) and alarm["enabled"]:
                    target = datetime.strptime(alarm["time"], "%H:%M")
                    now = datetime.now()

                    start = target.replace(year=now.year, month=now.month, day=now.day)
                    end = start + timedelta(seconds=29)

                    if start <= now <= end:
                        alarm_channel_id = get_config(alarm_guild_id)["alarm_channel"]
                        alarm_guild = await bot.fetch_guild(int(alarm_guild_id))
                        if alarm_guild is None:
                            continue
                        alarm_channel = await alarm_guild.fetch_channel(alarm_channel_id)
                        if alarm_channel is None:
                            continue
                        embed = discord.Embed(color=discord.Color.blurple(), title=f"C'est l'heure",
                                      description=f"{alarm["name"]}")
                        try:
                            await alarm_channel.send(f"{automatic_message}{alarm["name"]} <@{alarm_user_id.removesuffix(".json")}>",
                                                 embed=embed)
                        except discord.Forbidden:
                            return
                        if alarm["one_shot"]:
                            alarm["enabled"] = False
                            alarms[alarm_id] = alarm
                            set_alarms(alarm_user_id, alarm_guild_id, alarms)

async def check_effect_expiration(bot):
    """
    For every effect of every user, checks if the effect is outdated, if so, remove it and the potential role
    :param bot:
    :return:
    """
    for guild in bot.guilds:
        if not str(guild.id) in os.listdir("files/user_info/"):
            os.makedirs(f"files/user_info/{str(guild.id)}")
        config = get_config(guild.id)
        if not config["enable_shop"]:
            continue
        for user_id in os.listdir(f"files/user_info/{guild.id}/"):
            if user_id in [".gitignore", "default.json"]:
                continue
            user_id = user_id.removesuffix(".json")
            user_data = get_user_data(user_id, guild.id)
            shop = get_shop(guild.id)
            effects = user_data["temp_effects"].copy()
            for effect in effects:
                if not effect in shop:
                    del user_data["temp_effects"][effect]
                    continue

                now = datetime.now(UTC)
                expiration = datetime.fromisoformat(effects[effect])
                if expiration < now:
                    del user_data["temp_effects"][effect]

                    type = shop[effect]["use"]["type"]
                    if type == "mult_xp":
                        user_data["mult_xp"] = 1
                    elif type == "mult_money":
                        user_data["mult_money"] = 1

                    role_id = shop[effect]["use"]["role"]
                    role = await guild.fetch_role(role_id)
                    user = await guild.fetch_user(user_id)
                    if role in user.roles:
                        await user.remove_roles(role)

                    set_user_data(user.id, guild.id, user_data)

                    embed = discord.Embed(color=discord.Color.red(), title="Expiration d'un effet", description=f"Désolé {user.mention}, mais vous n'avez plus l'effet {shop[effect]["name"]}. Je vous retire le rôle {role.mention}...")
                    if config["xp_channel"]:
                        channel = await guild.fetch_channel(config["xp_channel"])
                    else:
                        channel = guild.text_channels[0]
                    await channel.send(f"{automatic_message}{user.mention}", embed=embed)

async def check_crafts(bot):
    """
    For every user in every server, checks if any crafting process as finished
    :param bot:
    :return:
    """
    for guild in bot.guilds:
        if not str(guild.id) in os.listdir("files/user_info/"):
            os.makedirs(f"files/user_info/{str(guild.id)}")
        config = get_config(guild.id)
        if not config["enable_shop"]:
            continue
        for user_id in os.listdir(f"files/user_info/{guild.id}/"):
            if user_id in [".gitignore", "default.json"]:
                continue
            user_id = user_id.removesuffix(".json")
            update_unlocked_recipes(user_id, guild.id)
            user_data = get_user_data(user_id, guild.id)
            for recipe_id, finished in user_data["crafting"].copy().items():
                finished = datetime.fromisoformat(finished)
                now = datetime.now(UTC)
                if finished <= now:
                    del user_data["crafting"][recipe_id]
                    craft = get_craft(guild.id)
                    shop = get_shop(guild.id)
                    embed = discord.Embed(color=discord.Color.purple(), title="Finition d'un bricolage", description=f"<@{user_id}>, ta fabrication est finie. Tu reçois : ")
                    for item_id, amount in craft[recipe_id]["output"].items():
                        if item_id in user_data["items"]:
                            user_data["items"][item_id] += amount
                        else:
                            user_data["items"][item_id] = amount
                        item = shop[item_id]
                        embed.description += f"\n- **{item["emoji"]} {item["name"]}** x **{amount}**"
                    set_user_data(user_id, guild.id, user_data)
                    if config["xp_channel"]:
                        channel = await guild.fetch_channel(config["xp_channel"])
                    else:
                        channel = guild.text_channels[0]
                    await channel.send(f"{automatic_message}<@{user_id}>", embed=embed)

async def check_gather(bot):
    for guild in bot.guilds:
        if not str(guild.id) in os.listdir("files/user_info/"):
            os.makedirs(f"files/user_info/{str(guild.id)}")
        config = get_config(guild.id)
        if not config["enable_shop"]:
            continue
        for user_id in os.listdir(f"files/user_info/{guild.id}/"):
            if user_id in [".gitignore", "default.json"]:
                continue
            user_id = user_id.removesuffix(".json")
            user_data = get_user_data(user_id, guild.id)
            if user_data["gathering"]:
                print(user_id)
                finished_gathering = datetime.fromisoformat(user_data["finished_gathering"])
                now = datetime.now(UTC)
                if finished_gathering < now:
                    gather = get_gather(guild.id)
                    place_id = user_data["gathering"]
                    ressources = list(gather[place_id]["ressources"].keys())
                    weight = list(gather[place_id]["ressources"].values())
                    item_id = choices(ressources, weights=weight)[0]
                    if not item_id in user_data["items"]:
                        user_data["items"][item_id] = 1
                    else:
                        user_data["items"][item_id] += 1
                    shop = get_shop(guild.id)
                    item = shop[item_id]
                    embed = discord.Embed(color=discord.Color.orange(), title="Finition d'une récolte", description=f"<@{user_id}>, votre récolte dans **{gather[place_id]['name']}** vous rapporte 1 **{item["emoji"]} {item["name"]}**.")
                    user_data["gathering"] = None
                    user_data["finished_gathering"] = None
                    set_user_data(user_id, guild.id, user_data)
                    if config["xp_channel"]:
                        channel = await guild.fetch_channel(config["xp_channel"])
                    else:
                        channel = guild.text_channels[0]
                    await channel.send(f"{automatic_message}<@{user_id}>", embed=embed)

async def check_nation_automation(bot):
    for guild in bot.guilds:
        if not str(guild.id) in os.listdir("files/user_info/"):
            os.makedirs(f"files/user_info/{str(guild.id)}")
        config = get_config(guild.id)
        if not config["enable_nation"]:
            continue

        nations = get_nations(guild.id)
        for nation_id, nation in nations.items():
            for location_id, location in nation["automation"]["farm"].items():
                if not location:
                    continue

                if location["state"] == "working":
                    gathering = datetime.fromisoformat(location["gathering"])
                    now = datetime.now(UTC)
                    if now > gathering:
                        gather = get_gather(guild.id)
                        place_id = location["place"]

                        warehouse_upgrade = nation["upgrades"]["warehouse"]
                        max_items = warehouse_upgrade * 30 if warehouse_upgrade != 5 else 99999999999
                        items_count = 0
                        for item_id, amount in nation["items"].items():
                            items_count += amount
                        items_count += 1

                        if items_count <= max_items:
                            ressources = list(gather[place_id]["ressources"].keys())
                            weight = list(gather[place_id]["ressources"].values())
                            item_id = choices(ressources, weights=weight)[0]
                            if not item_id in nation["items"]:
                                nation["items"][item_id] = 1
                            else:
                                nation["items"][item_id] += 1

                            location["state"] = "ready"
                            set_nation(nation_id, guild.id, nation)

                        else:
                            location["state"] = "ready"
                            set_nation(nation_id, guild.id, nation)

                if location["state"] == "ready":
                    gather = get_gather(guild.id)
                    if not location["place"]:
                        continue
                    place_id = location["place"]
                    place = gather[place_id]
                    warehouse_upgrade = nation["upgrades"]["warehouse"]
                    max_items = warehouse_upgrade * 30 if warehouse_upgrade != 5 else 99999999999
                    items_count = 0
                    for item_id, amount in nation["items"].items():
                        items_count += amount
                    items_count += 1
                    if items_count <= max_items:
                        shop = get_shop(guild.id)
                        automata_id = location["automata"]
                        automata = shop[automata_id]
                        gathering = datetime.isoformat(
                            (parse_duration(place["duration"]) - datetime.now(UTC)) / automata["use"]["efficiency"] + datetime.now(UTC))

                        location["gathering"] = gathering
                        location["state"] = "working"

                        set_nation(nation_id, guild.id, nation)

            for location_id, location in nation["automation"]["factory"].items():
                if not location:
                    continue

                if location["state"] == "working":
                    crafting = datetime.fromisoformat(location["crafting"])
                    now = datetime.now(UTC)
                    if now > crafting:
                        craft = get_craft(guild.id)
                        recipe_id = location["craft"]
                        recipe = craft[recipe_id]
                        can_craft = True
                        for item_id, amount in recipe["input"].items():
                            if item_id in nation["items"]:
                                if nation["items"][item_id] >= amount:
                                    continue
                            can_craft = False
                            break

                        if not can_craft:
                            location["state"] = "ready"
                            set_nation(nation_id, guild.id, nation)
                            continue

                        warehouse_upgrade = nation["upgrades"]["warehouse"]
                        max_items = warehouse_upgrade * 30 if warehouse_upgrade != 5 else 99999999999
                        items_count = 0
                        for item_id, amount in nation["items"].items():
                            items_count += amount
                        for amount in recipe["input"].values():
                            items_count -= amount
                        for amount in recipe["output"].values():
                            items_count += amount

                        if items_count <= max_items:
                            for item_id, amount in recipe["input"].items():
                                nation["items"][item_id] -= amount
                                if nation["items"][item_id] <= 0:
                                    del nation["items"][item_id]
                            for item_id, amount in recipe["output"].items():
                                if not item_id in nation["items"]:
                                    nation["items"][item_id] = amount
                                else:
                                    nation["items"][item_id] += amount

                            location["state"] = "ready"
                            set_nation(nation_id, guild.id, nation)
                        else:
                            location["state"] = "ready"
                            set_nation(nation_id, guild.id, nation)

                if location["state"] == "ready":
                    if not location["craft"]:
                        continue

                    craft = get_craft(guild.id)
                    recipe_id = location["craft"]
                    recipe = craft[recipe_id]
                    can_craft = True
                    for item_id, amount in recipe["input"].items():
                        if item_id in nation["items"]:
                            if nation["items"][item_id] >= amount:
                                continue
                        can_craft = False
                        break
                    if can_craft:
                        warehouse_upgrade = nation["upgrades"]["warehouse"]
                        max_items = warehouse_upgrade * 30 if warehouse_upgrade != 5 else 99999999999
                        items_count = 0
                        for item_id, amount in nation["items"].items():
                            items_count += amount
                        for amount in recipe["input"].values():
                            items_count -= amount
                        for amount in recipe["output"].values():
                            items_count += amount
                        if items_count <= max_items:
                            shop = get_shop(guild.id)
                            automata_id = location["automata"]
                            automata = shop[automata_id]
                            crafting = datetime.isoformat((parse_duration(recipe["duration"]) - datetime.now(UTC)) / automata["use"]["efficiency"] + datetime.now(UTC))

                            location["crafting"] = crafting
                            location["state"] = "working"

                            set_nation(nation_id, guild.id, nation)

            for location_id, location in nation["automation"]["online_shop"].items():
                if not location:
                    continue

                if location["state"] == "ready":
                    if not location["item"]:
                        continue

                    item_id = location["item"]
                    if item_id in nation["items"]:
                        amount = nation["items"][item_id]
                        shop = get_shop(guild.id)
                        sell_price = shop[item_id]["sell_price"]
                        efficiency = shop[location["automata"]]["use"]["efficiency"]
                        sell_price *= efficiency

                        bank_upgrade = nation["upgrades"]["bank"]
                        max_money = bank_upgrade * 2000 if bank_upgrade != 5 else 99999999999
                        for i in range(amount):
                            if sell_price + nation["money"] <= max_money:
                                nation["money"] += sell_price
                                nation["items"][item_id] -= 1
                                if nation["items"][item_id] == 0:
                                    del nation["items"][item_id]

                                set_nation(nation_id, guild.id, nation)