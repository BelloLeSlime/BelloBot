#import stuff
import json
import os
from types import CoroutineType
from typing import Sequence, Any

import ddgs.exceptions
import discord
from discord import Embed, File, GuildSticker, StickerItem, AllowedMentions, Message, MessageReference, PartialMessage, \
    Poll
from discord.ext import commands
from discord.errors import *
from discord.ui.view import BaseView
from google import genai
from google.genai.types import GenerateContentConfig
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
import shlex
import typing
import inspect
import types
from copy import copy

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
                config=GenerateContentConfig(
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
                config=GenerateContentConfig(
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


def ask(prompt: str, config: str, history: list):
    chat = client.chats.create(
        model=model,
        config=GenerateContentConfig(
            system_instruction=config
        ),
        history=history
    )
    response = chat.send_message(prompt)
    answer = response.text
    return answer

def get_ai_config(guild: discord.Guild, profile: str):
    remembers = get_remembers(guild.id).get(profile)
    system_str = system
    if remembers:
        for remember in remembers:
            system_str += "\n" + remembers[remember]
    system_str += f"\nLe serveur dans lequel tu es s'appelle {guild.name}."
    system_str += f"\nVoici la description de ce serveur : {guild.description}"
    emojis = guild.emojis
    if emojis is not None:
        system_str += "\nVoici les émojis du serveur : "
        for emoji in emojis:
            system_str += "\n- " + str(emoji)
    system_str += "\nVoici les salons du serveur et leurs ID : "
    for channel in guild.channels:
        system_str += f"\n- {channel.name} : {channel.type} (ID : {channel.id})"
    for role in guild.roles:
        system_str += f"\n- {role.name} (ID : {role.id})"
    usernames = read_json("files/usernames.json")
    if usernames:
        system_str += f"\nVoici la liste des gens que tu connais et leur ID (certains ne sont pas sur le serveur) :"
        for user_id, username in usernames.items():
            system_str += "\n- " + username + " : " + user_id
    return system_str

def get_dm_ai_config():
    return system

class AIContext(commands.Context):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.captured_messages = []

    async def send(self,
                   content: str | None = None,
                   *,
                   tts: bool = False,
                   embed: Embed | None = None,
                   embeds: Sequence[Embed] | None = None,
                   file: File | None = None,
                   files: Sequence[File] | None = None,
                   stickers: Sequence[GuildSticker | StickerItem] | None = None,
                   delete_after: float | int | None = None,
                   nonce: str | int | None = None,
                   allowed_mentions: AllowedMentions | None = None,
                   reference: Message | MessageReference | PartialMessage | None = None,
                   mention_author: bool | None = None,
                   view: BaseView | None = None,
                   suppress_embeds: bool = False,
                   ephemeral: bool = False,
                   silent: bool = False,
                   poll: Poll | None = None) -> CoroutineType[Any, Any, Message]:
        self.captured_messages.append(
            (f"{content if content else ""}{f" Embed : titre : {embed.title} | description : {embed.description} | footer : {embed.footer.text if embed.footer else "None"}" if embed else ""}", view)
        )
        if not ephemeral:
            return await super().send(
                content=content,
                tts=tts,
                embed=embed,
                embeds=embeds,
                file=file,
                files=files,
                stickers=stickers,
                delete_after=delete_after,
                nonce=nonce,
                allowed_mentions=allowed_mentions,
                reference=reference,
                mention_author=mention_author,
                view=view,
                suppress_embeds=suppress_embeds,
                ephemeral=ephemeral,
                silent=silent,
                poll=poll
            )

class AIInteraction(discord.Interaction):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.captured_messages = []
        self._ai_followup = AIFollowup(self)

    def capture_message(self, content: str | None = None, embed: discord.Embed | None = None, view: discord.ui.View | None = None, modal: discord.ui.Modal | None = None):
        self.captured_messages.append((
            f"{content if content else ""}{f" Embed : titre : {embed.title} | description : {embed.description} | footer : {embed.footer.text if embed.footer else "None"}" if embed else ""}",
            view,
            modal
        ))

    @property
    def response(self):
        if not hasattr(self, "_ai_response"):
            self._ai_response = AIInteractionResponse(self)

        return self._ai_response

    @property
    def followup(self):
        return self._ai_followup

class AIInteractionResponse(discord.InteractionResponse):
    async def _send(self, content=None, **kwargs):
        interaction: AIInteraction = self._parent
        interaction.capture_message(content, kwargs.get("embed"), kwargs.get("view"))

    async def send_message(self, content=None, **kwargs):
        if self.is_done():
            raise discord.InteractionResponded(self._parent)
        self._response_type = discord.InteractionResponseType.channel_message
        await self._send(content, **kwargs)

    async def edit_message(self, **kwargs):
        # pas de vrai message d'interaction : on en envoie un nouveau
        self._response_type = discord.InteractionResponseType.message_update
        kwargs.pop("attachments", None)
        await self._send(**kwargs)

    async def defer(self, **kwargs):
        self._response_type = discord.InteractionResponseType.deferred_channel_message

    async def send_modal(self, modal):
        self._response_type = discord.InteractionResponseType.modal
        self._parent.capture_message(modal=modal)

class AIFollowup:
    def __init__(self, interaction):
        self.interaction = interaction

    async def send(self, content=None, **kwargs):
        kwargs.pop("wait", None)
        await self.interaction.response._send(content, **kwargs)

class ProfileUser(discord.User):
    fake_display_name = "BelloBot"
    def __init__(self, user: discord.User, profile, webhook_id):
        self.fake_display_name = profile
        super().__init__(
            state = user._state,
            data = {
                "id": webhook_id,
                "username": profile,
                "discriminator": user.discriminator,
                "avatar": user._avatar,
                "global_name": profile,
                "bot": True,
            }
        )

    @property
    def display_name(self):
        return self.fake_display_name

class ProfileMember(discord.Member):
    fake_display_name = "BelloBot"
    def __init__(self, member: discord.Member, profile, webhook_id):
        self.fake_display_name = profile
        super().__init__(
            state=member._state,
            data={
                "avatar": member._avatar if member._avatar else "https://slimepunk.fr/img/BelloBot.png",
                "roles": member._roles,
                "joined_at": member.joined_at.isoformat(),
                "deaf": False,
                "mute": False,
                "flags": member._flags,
                "user": {
                    "id": webhook_id,
                    "username": profile,
                    "global_name": profile,
                    "discriminator": member._user.discriminator,
                    "avatar": member._user._avatar if member._user._avatar else "https://slimepunk.fr/img/BelloBot.png",
                    "bot": True,
                },
            },
            guild=member.guild
        )

    @property
    def display_name(self):
        return self.fake_display_name

def create_ai_interaction(bot: commands.Bot, message, profile = "BelloBot", webhook_id = None):
    data = {
        "id": str(message.id),
        "application_id": str(bot.application_id),
        "type": 2,
        "token": "fake_token",
        "version": 1,
        "channel_id": str(message.channel.id),
        "guild_id": str(message.guild.id) if message.guild else None,
        "locale": "fr",
        "guild_locale": "fr",
        "data": {
            "id": str(message.id),
            "name": "ai_command",
            "type": 1,
            "options": []
        },
        "user": {
            "id": str(bot.user.id) if profile == "BelloBot" else str(webhook_id) if webhook_id else str(bot.user.id),
            "username": profile,
            "discriminator": bot.user.discriminator,
            "avatar": bot.user._avatar,
            "bot": True
        },
        "attachment_size_limit": 10_485_760,
        "entitlement_sku_ids": [],
        "entitlements": [],
        "authorizing_integration_owners": {},
        "context": 0,
    }

    interaction = AIInteraction(
        data=data,
        state=bot._connection
    )

    interaction.user = bot.user if profile == "BelloBot" else ProfileUser(copy(bot.user), profile, webhook_id)
    interaction.ai_channel = message.channel

    return interaction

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
    for profile in profiles:
        wh = []
        for webhook in profiles[profile]["webhook_id"].values():
            wh.append(webhook)
        webhooks[profiles[profile]["main_webhook_id"]] = wh

    return webhooks

def get_known_webhooks_list(guild_id):
    profiles = get_profiles(guild_id)
    webhooks = []
    for profile in profiles:
        for webhook in profiles[profile]["webhook_id"].values():
            webhooks.append(webhook)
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
    for main_wh, wh in webhooks.items():
        if author in wh:
            author = main_wh
    if not dm:
        messages = read_json(f"files/messages/{guild_id}.json")
        messages["messages"].append({"author": author, "content": content, "channel": channel, "time": time})
        write_json(messages, f"files/messages/{guild_id}.json")
    else:
        messages = read_json(f"files/dms/{guild_id}.json")
        messages["messages"].append({"author": author, "content": content, "channel": channel, "time": time})
        write_json(messages, f"files/dms/{guild_id}.json")

def add_message_to_list(bot, messages, guild_id, author, content, channel, time, profile):
    webhooks = get_known_webhooks(guild_id)
    if profile != "BelloBot":
        role = "user"
        main_webhook_id = get_profiles(guild_id)[profile]["main_webhook_id"]
        for prfl, wh in webhooks.items():
            if author in wh and prfl == main_webhook_id:
                role = "model"
                break
    else:
        role = "model" if author == bot.user.id else "user"
    if role == "user":
        username = get_username(author)
        if username is None:
            username = f"User {author}"
        messages.append({"role": "user", "parts": [{
                                                       "text": f"({username} dans {channel} à {datetime.fromisoformat(time).__format__("%d/%m/%Y %H:%M:%S")}) {content}"}]})
    else:
        messages.append({"role": "model", "parts": [{"text": content}]})
    return messages

def add_dm_message_to_list(bot, messages, author, content, time):
    if author == bot.user.id:
        messages.append({"role": "model", "parts": [{"text": content}]})
    else:
        username = get_username(author)
        if username is None:
            username = f"User {author}"
        messages.append({"role": "user", "parts": [{"text": f"({username} en MP à {datetime.fromisoformat(time).__format__("%d/%m/%Y %H:%M:%S")}) {content}"}]})
    return messages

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

def get_ai_command_permissions(guild_id):
    ai_commands = read_json(f"files/ai_commands/{guild_id}.json")
    if not ai_commands:
        ai_commands = read_json(f"files/ai_commands/default.json")
    else:
        default = read_json(f"files/ai_commands/default.json")
        for command in default:
            if not command in ai_commands:
                ai_commands[command] = default[command]
    return ai_commands

def set_ai_command_permissions(guild_id, data):
    write_json(data, f"files/ai_commands/{guild_id}.json")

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

async def parse_text(text):
    """
    Executes the AI's commands, such as /gif or /search
    :param text:
    :param message:
    :param dm:
    :return:
    """

    if "/ignore;" in text:
        return ""

    pattern = r'/react\s*(.+?);'
    matches = re.findall(pattern, text)
    for m in matches:
        text = text.replace(f"/react {m};", "")

    pattern = r'/gif\s*"([^"]+)";'
    matches = re.findall(pattern, text)
    for m in matches:
        gif = get_gif(m) #get the GIF

        if gif:
            text = text.replace(f'/gif "{m}";', gif)

    pattern = r'/search\s*"([^"]+)";'
    matches = re.findall(pattern, text)
    for m in matches:
        text = text.replace(f'/search "{m}";', "")

    pattern = r'/surf\s*"([^"]+)";'
    matches = re.findall(pattern, text)
    for m in matches:
        text = text.replace(f'/surf "{m}";', "")

    pattern = r'/command\s*(.+?);'
    matches = re.findall(pattern, text)
    for m in matches:
        text = text.replace(f'/command {m};', "")

    pattern = r'/button\s*(.+?);'
    matches = re.findall(pattern, text)
    for m in matches:
        text = text.replace(f'/button {m};', "")

    pattern = r'/select\s*(.+?);'
    matches = re.findall(pattern, text)
    for m in matches:
        text = text.replace(f'/select {m};', "")

    pattern = r'/modal\s*(.+?);'
    matches = re.findall(pattern, text)
    for m in matches:
        text = text.replace(f'/modal {m};', "")

    return text

def parse_command(text: str):
    parts = shlex.split(text)

    if not parts:
        return None, []

    command = parts[0]
    arguments = parts[1:]

    return command, arguments

async def convert_argument(bot, ctx, value: str, annotation, profiles):
    guild = ctx.guild

    # Types optionnels et unions
    origin = typing.get_origin(annotation)

    if origin in (typing.Union, types.UnionType):
        possible_types = typing.get_args(annotation)

        for possible_type in possible_types:
            if possible_type is type(None):
                continue

            try:
                return await convert_argument(
                    bot, ctx, value, possible_type, profiles
                )
            except (ValueError, TypeError):
                continue

        raise ValueError(f"Impossible de convertir {value}")

    # Types simples
    if annotation is str:
        return value

    if annotation is int:
        return int(value)

    if annotation is float:
        return float(value)

    if annotation is bool:
        normalized = value.casefold()

        if normalized in ("true", "1", "yes", "oui", "on", "vrai"):
            return True

        if normalized in ("false", "0", "no", "non", "off", "faux"):
            return False

        raise ValueError(f"Booléen invalide : {value}")

    # Utilisateur / membre
    if annotation in (discord.Member, discord.User):
        if not guild:
            raise ValueError("Commande hors serveur.")

        user_id = int(value.removeprefix("@"))

        if annotation is discord.Member:
            member = guild.get_member(user_id)

            if member is None:
                member = await guild.fetch_member(user_id)

            return member

        if user_id in get_known_webhooks(ctx.guild.id):
            profile = None
            for profile, profile_data in profiles.items():
                if profile_data["main_webhook_id"] == user_id:
                    break
            if profile:
                user = ProfileUser(copy(bot.user), profile, webhook_id=user_id)

                return user

        user = ctx.bot.get_user(user_id)

        if user is None:
            user = await ctx.bot.fetch_user(user_id)

        return user

    # Rôle
    if annotation is discord.Role:
        if not guild:
            raise ValueError("Commande hors serveur.")

        role_id = int(value.removeprefix("@&"))

        role = guild.get_role(role_id)
        return role

    # Salons
    channel_types = (
        discord.TextChannel,
        discord.VoiceChannel,
        discord.CategoryChannel,
        discord.StageChannel,
        discord.ForumChannel,
    )

    if annotation in channel_types:
        if not guild:
            raise ValueError("Commande hors serveur.")

        channel_id = int(value.removeprefix("#"))

        channel = guild.get_channel(channel_id)

        if channel and isinstance(channel, annotation):
            return channel

    raise ValueError(
        f"Type non pris en charge : {annotation}"
    )

def fill_modal(modal: discord.ui.Modal, arguments: str):
    values = {}

    for argument in shlex.split(arguments):
        if "=" not in argument:
            print(arguments)
            raise ValueError(f"Argument invalide : {argument}")

        key, value = argument.split("=", 1)
        values[key] = value

    for item in modal.children:
        if not isinstance(item, discord.ui.Label):
            continue

        component = item.component
        label = item.text

        if label not in values:
            continue

        value = values[label]

        if isinstance(component, discord.ui.TextInput):
            component._value = value

        elif isinstance(component, discord.ui.Checkbox):
            if value.lower() not in ("true", "false", "yes", "no", "oui", "non", "vrai", "faux", "on", "off"):
                raise ValueError(
                    f"La checkbox {label} attend True ou False."
                )

            component._value = value.lower() in ["true", "yes", "oui", "vrai", "on"]

        elif isinstance(component, discord.ui.Select):
            valid = False
            for option in component.options:
                if option.value == value:
                    valid = True
                    break
            if not valid:
                raise ValueError(
                    "Il n'y a pas cet option pour ce select"
                )
            component._values = [value]

        else:
            raise ValueError(
                f"Type de composant non pris en charge : {type(component).__name__}"
            )

    return values

async def execute_commands(bot, text, message, profile, previous_view: discord.ui.View, previous_modal: discord.ui.Modal):
    prompts = []
    view = None
    modal = None

    pattern = r'/react\s*(.+?);'
    matches = re.findall(pattern, text)
    for m in matches:
        emoji = shlex.split(m)[0]
        try:
            await message.add_reaction(emoji)
        except Exception as e:
            continue

    pattern = r'/search\s*"([^"]+)";'
    for m in re.findall(pattern, text):
        result = search(m)
        prompts.append(result)

    pattern = r'/surf\s*"([^"]+)";'
    for m in re.findall(pattern, text):
        result = surf(m)
        prompts.append(result)

    pattern = r'/command\s*(.+?);'
    for m in re.findall(pattern, text):

        if isinstance(message, commands.Context):
            prompts.append("On vous parle depuis /ask : vous ne pouvez pas (encore) utiliser vos commandes depuis le /ask.")
            continue

        command, arguments = parse_command(m)

        ai_commands = get_ai_command_permissions(message.guild.id)
        if not ai_commands[command]:
            prompts.append("Vous n'êtes pas autorisé à utiliser cette commande. Si un utilisateur vous a demandé d'utiliser cette commande, demandez-lui de vous donner la permission avec `/manage_ai_commands`.")
            continue

        cmd = bot.get_command(command)

        if not cmd:
            prompts.append("Cette commande n'existe pas.")
            continue

        ctx: AIContext = await bot.get_context(message, cls=AIContext)
        if profile == "BelloBot":
            ctx.author = message.guild.me
        else:
            profile_data = get_profiles(ctx.guild.id)[profile]
            ctx.author = ProfileMember(copy(message.guild.me), profile, profile_data["main_webhook_id"])


        params = list(cmd.clean_params.values())

        if len(arguments) > len(params):
            prompts.append("Trop d'arguments.")
            continue

        converted_args = []
        converted_kwargs = {}

        error = False
        for i, param in enumerate(params):
            if i >= len(arguments):
                if param.default is not inspect.Parameter.empty:
                    continue

                prompts.append(f"Argument manquant : {param.name}")
                error = True
                break

            annotation = param.annotation

            try:
                converted = await convert_argument(
                    bot,
                    ctx,
                    arguments[i],
                    annotation,
                    get_profiles(ctx.guild.id)
                )
            except ValueError as e:
                prompts.append(f"Paramètre {param.name} de la commande {command} invalide : {e}")
                error = True
                break

            if param.kind == inspect.Parameter.KEYWORD_ONLY:
                converted_kwargs[param.name] = converted
            else:
                converted_args.append(converted)
        if error:
            continue

        # Vérification des checks Discord.py
        if not await cmd.can_run(ctx):
            prompts.append("Commande non autorisée.")
            continue

        await cmd(ctx, *converted_args, **converted_kwargs)
        bot.logger.info(
            f"Executed {command} command in {ctx.guild.name} (ID: {ctx.guild.id}) by {ctx.author} (BelloBot Profile) (ID: {ctx.author.id})"
        )

        await asyncio.sleep(1)

        for msg in ctx.captured_messages:
            prompt_str = msg[0]
            if msg[1]:
                view = msg[1]
                prompt_str += "\nView avec ces components :"
                for item in view.children:
                    if isinstance(item, discord.ui.Button):
                        prompt_str += f"\nBoutton {item.custom_id} : {item.label}{", désactivé" if item.disabled else ""}"
                    elif isinstance(item, discord.ui.Select):
                        prompt_str += f"\nSélection {item.custom_id} : {item.placeholder}{", désactivé" if item.disabled else ""}"
                        for option in item.options:
                            prompt_str += f"\n- Option : {option.emoji} {option.label} | {option.description}. Valeur : {option.value}"
                prompt_str += "\n"
            prompts.append(prompt_str + "\n")
            if view:
                break

    pattern = r'/button\s*(.+?);'
    for m in re.findall(pattern, text)[0:1]:
        m = m.replace('"', "")
        button_id = m

        if not previous_view:
            prompts.append("Il n'y a aucune view actuellement.")
            break

        button = next(
            (
                child for child in previous_view.children
                if isinstance(child, discord.ui.Button)
                   and child.custom_id == button_id
            ),
            None
        )
        if not button:
            prompts.append("Il n'y a aucun boutton avec cet ID.")
            view = previous_view
            break

        if button.disabled:
            prompts.append("Ce boutton est désactivé")
            view = previous_view
            break

        if profile != "BelloBot":
            webhook_id = get_profiles(message.guild.id)[profile]["main_webhook_id"]
        else:
            webhook_id = None

        interaction = create_ai_interaction(bot, message, profile, webhook_id)

        await button.callback(interaction)

        await asyncio.sleep(1)

        for msg in interaction.captured_messages:
            prompt_str = msg[0]
            if msg[1]:
                view = msg[1]
                prompt_str += "\nView avec ces components :"
                for item in view.children:
                    if isinstance(item, discord.ui.Button):
                        prompt_str += f"\nBoutton {item.custom_id} : {item.label}{", désactivé" if item.disabled else ""}"
                    elif isinstance(item, discord.ui.Select):
                        prompt_str += f"\nSélection {item.custom_id} : {item.placeholder}{", désactivé" if item.disabled else ""}"
                        for option in item.options:
                            prompt_str += f"\n- Option : {option.emoji} {option.label} | {option.description}. Valeur : {option.value}"
                prompt_str += "\n"
            if msg[2]:
                modal: discord.ui.Modal = msg[2]
                prompt_str += f"\nModal {modal.title} avec ces components :"
                for item in modal.children:
                    if isinstance(item, discord.ui.Label):
                        component = item.component
                        if isinstance(component, discord.ui.TextInput):
                            prompt_str += f"\nText Input : {item.text} | {item.description}"
                        elif isinstance(component, discord.ui.Checkbox):
                            prompt_str += f"\nCheckbox : {item.text} | {item.description}"
                        elif isinstance(component, discord.ui.Select):
                            prompt_str += f"\nSelect (dans le modal, pas de /select) : {item.text} | {item.description}"
                            for option in component.options:
                                prompt_str += f"\n- Option : {option.emoji} {option.label} | {option.description}. Valeur : {option.value}"
                prompt_str += "\n"
            prompts.append(prompt_str+"\n")
            if view:
                break
            if modal:
                break

    pattern = r'/select\s*(.+?);'
    for m in re.findall(pattern, text)[0:1]:
        parts = shlex.split(m)
        if len(parts) < 2:
            prompts.append("Pas assez d'arguments, il faut l'ID du select et la value de l'option choisie")
            break

        if len(parts) > 2:
            prompts.append("Trop d'arguments, il faut l'ID du select et la value de l'option choisie")
            break

        if not previous_view:
            prompts.append("Il n'y a aucune view actuellement.")
            break

        select_id = parts[0]
        option_value = parts[1]

        select = next(
            (
                child for child in previous_view.children
                if isinstance(child, discord.ui.Select)
                   and child.custom_id == select_id
            ),
            None
        )
        if not select:
            prompts.append("Il n'y a aucun select avec cet ID.")
            view = previous_view
            break

        if select.disabled:
            prompts.append("Ce select est désactivé")
            view = previous_view
            break

        valid = False
        for option in select.options:
            if option.value == option_value:
                valid = True
                break

        if not valid:
            prompts.append("Aucune option de ce select ne correspond à cette valeur")
            view = previous_view
            break

        if profile != "BelloBot":
            webhook_id = get_profiles(message.guild.id)[profile]["main_webhook_id"]
        else:
            webhook_id = None

        interaction = create_ai_interaction(bot, message, profile, webhook_id)
        select._values = [option_value]

        await select.callback(interaction)

        await asyncio.sleep(1)

        for msg in interaction.captured_messages:
            prompt_str = msg[0]
            if msg[1]:
                view = msg[1]
                prompt_str += "\nView avec ces components :"
                for item in view.children:
                    if isinstance(item, discord.ui.Button):
                        prompt_str += f"\nBoutton {item.custom_id} : {item.label}{", désactivé" if item.disabled else ""}"
                    elif isinstance(item, discord.ui.Select):
                        prompt_str += f"\nSélection {item.custom_id} : {item.placeholder}{", désactivé" if item.disabled else ""}"
                        for option in item.options:
                            prompt_str += f"\n- Option : {option.emoji} {option.label} | {option.description}. Valeur : {option.value}"
                prompt_str += "\n"
            if msg[2]:
                modal: discord.ui.Modal = msg[2]
                prompt_str += f"\nModal {modal.title} avec ces components :"
                for item in modal.children:
                    if isinstance(item, discord.ui.Label):
                        component = item.component
                        if isinstance(component, discord.ui.TextInput):
                            prompt_str += f"\nText Input : {item.text} | {item.description}"
                        elif isinstance(component, discord.ui.Checkbox):
                            prompt_str += f"\nCheckbox : {item.text} | {item.description}"
                        elif isinstance(component, discord.ui.Select):
                            prompt_str += f"\nSelect (dans le modal, pas de /select) : {item.text} | {item.description}"
                            for option in component.options:
                                prompt_str += f"\n- Option : {option.emoji} {option.label} | {option.description}. Valeur : {option.value}"
                prompt_str += "\n"
            prompts.append(prompt_str + "\n")
            if view:
                break
            if modal:
                break

    pattern = r'/modal\s*(.+?);'
    for m in re.findall(pattern, text)[0:1]:
        if not previous_modal:
            prompts.append("Il n'y a pas de modal actuellement")
            break

        try:
            fill_modal(previous_modal, m)
        except ValueError as e:
            prompts.append(str(e))
            modal = previous_modal
            break

        modal = previous_modal

        if profile != "BelloBot":
            webhook_id = get_profiles(message.guild.id)[profile]["main_webhook_id"]
        else:
            webhook_id = None

        interaction = create_ai_interaction(
            bot, message, profile, webhook_id
        )

        await modal.on_submit(interaction)

        await asyncio.sleep(1)

        for msg in interaction.captured_messages:
            prompt_str = msg[0]
            if msg[1]:
                view = msg[1]
                prompt_str += "\nView avec ces components :"
                for item in view.children:
                    if isinstance(item, discord.ui.Button):
                        prompt_str += f"\nBoutton {item.custom_id} : {item.label}{", désactivé" if item.disabled else ""}"
                    elif isinstance(item, discord.ui.Select):
                        prompt_str += f"\nSélection {item.custom_id} : {item.placeholder}{", désactivé" if item.disabled else ""}"
                        for option in item.options:
                            prompt_str += f"\n- Option : {option.emoji} {option.label} | {option.description}. Valeur : {option.value}"
                prompt_str += "\n"
            prompts.append(prompt_str + "\n")
            if view:
                break

        break

    return prompts, view, modal

async def execute_dm_commands(bot, text, message):
    prompts = []

    pattern = r'/react\s*(.+?);'
    matches = re.findall(pattern, text)
    for m in matches:
        emoji = shlex.split(m)[0]
        try:
            await message.add_reaction(emoji)
        except Exception as e:
            continue

    pattern = r'/search\s*"([^"]+)";'
    for m in re.findall(pattern, text):
        try:
            result = search(m)
        except ddgs.exceptions.DDGSException:
            result = "Page non trouvée"
        prompts.append(result)

    pattern = r'/surf\s*"([^"]+)";'
    for m in re.findall(pattern, text):
        result = surf(m)
        prompts.append(result)

    if "/command" in text or "/button" in text or "/select" in text or "/modal" in text:
        prompts.append("Tu es en MP : tu ne peux pas (encore) exécuter tes propres commandes.")

    return prompts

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

async def analyze_image_from_message(content, message):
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
    return content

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

    active_profiles = await get_active_profiles(bot, message)
    should_respond = (message.author != bot.user or not message.webhook_id) and active_profiles

    if should_respond:
        async with message.channel.typing():
            await analyze_image_from_message(content, message)
    else:
        await analyze_image_from_message(content, message)

    if should_respond:
        profiles = get_profiles(message.guild.id)
        messages = {}
        for profile in active_profiles:
            messages[profile] = get_messages(bot, message.guild.id, profile)
        new_messages = []
        new_messages_raw = []
        for i, profile in enumerate(active_profiles):
            if profile != "BelloBot":
                profile_data = profiles[profile]
            async with message.channel.typing():
                prompt = f"({message.author.display_name} dans {message.channel.name} à {datetime.now().strftime("%d/%m/%Y/ %H:%M:%S")}) {content}"
                ctn = content
                author_id = message.author.id
                view = None
                modal = None
                error_count = 0
                while True:
                    try:
                        answer = ask(
                            prompt=prompt,
                            config=get_ai_config(message.guild, profile),
                            history=messages[profile] + new_messages,
                        )
                        error_count = 0
                        to_send = await parse_text(answer)
                        new_messages = add_message_to_list(
                            bot,
                            new_messages,
                            message.guild.id,
                            author_id,
                            ctn,
                            message.channel.name,
                            datetime.now().isoformat(),
                            profile
                        )
                        new_messages_raw.append((
                            author_id,
                            ctn,
                            datetime.now().isoformat()
                        ))
                        if profile == "BelloBot":
                            new_messages = add_message_to_list(
                                bot,
                                new_messages,
                                message.guild.id,
                                bot.user.id,
                                answer,
                                message.channel.name,
                                datetime.now().isoformat(),
                                profile
                            )
                            new_messages_raw.append((
                                bot.user.id,
                                answer,
                                datetime.now().isoformat()
                            ))
                        else:
                            webhook_id = profile_data["webhook_id"].get(str(message.channel.id))
                            if not webhook_id:
                                webhook_id = profile_data["main_webhook_id"]
                            new_messages = add_message_to_list(
                                bot,
                                new_messages,
                                message.guild.id,
                                webhook_id,
                                answer,
                                message.channel.name,
                                datetime.now().isoformat(),
                                profile
                            )
                            new_messages_raw.append((
                                webhook_id,
                                answer,
                                datetime.now().isoformat()
                            ))
                        if to_send.strip():
                            if profile == "BelloBot":
                                if author_id != 0:
                                    await message.reply(to_send)
                                else:
                                    await message.channel.send(to_send)
                            else:
                                await send_as_profile(
                                    name=profile,
                                    pp_url=profile_data["pp_url"],
                                    guild_id=message.guild.id,
                                    content=to_send,
                                    bot=bot,
                                    channel_id=message.channel.id,
                                )

                        result, view, modal = await execute_commands(bot, answer, message, profile, view, modal)
                        if not result:
                            break
                        prompt = ""
                        for res in result:
                            prompt += res + "\n\n"
                        ctn = prompt
                        author_id = 0

                    except errors.ServerError:
                        error_count += 1
                        if error_count >= 5:
                            new_messages = add_message_to_list(
                                bot,
                                new_messages,
                                message.guild.id,
                                author_id,
                                ctn,
                                message.channel.name,
                                datetime.now().isoformat(),
                                profile
                            )
                            new_messages_raw.append((
                                author_id,
                                ctn,
                                datetime.now().isoformat()
                            ))
                            new_messages = add_message_to_list(
                                bot,
                                new_messages,
                                message.guild.id,
                                0,
                                "Le serveur de Google peine en ce moment, ou il n'y a plus de crédits : tu n'a pas pu répondre.",
                                message.channel.name,
                                datetime.now().isoformat(),
                                profile
                            )
                            new_messages_raw.append((
                                0,
                                "Le serveur de Google peine en ce moment, ou il n'y a plus de crédits : tu n'a pas pu répondre.",
                                datetime.now().isoformat()
                            ))
                            await message.channel.send(
                                f"{automatic_message}Désolé, mais le serveur de Google peine "
                                "en ce moment, ou il n'y a plus de crédits. "
                                "Veuillez réessayer plus tard !"
                            )
                            break
                        continue

            for j, message_raw in enumerate(new_messages_raw):
                if i == j == 0 or j != 0:
                    author = message_raw[0]
                    content = message_raw[1]
                    date = message_raw[2]
                    add_message(
                        message.guild.id,
                        author,
                        content,
                        message.channel.name,
                        date
                    )
            new_messages_raw.clear()

    else:
        if not (message.author == bot.user or message.author.id in get_known_webhooks_list(message.guild.id)):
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

        try:
            ai_answer = ask(prompt, get_ai_config(message.guild, "BelloBot"), get_messages(bot, message.guild.id, "BelloBot"))
        except errors.ServerError:
            return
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

    messages = get_dm(bot, message.author.id)
    new_messages = []
    new_messages_raw = []
    async with message.channel.typing():
        prompt = f"({message.author.display_name} en MP à {datetime.now().strftime("%d/%m/%Y/ %H:%M:%S")}) {content}"
        ctn = content
        author_id = message.author.id
        error_count = 0
        while True:
            try:
                answer = ask(
                    prompt=prompt,
                    config=get_dm_ai_config(),
                    history=messages + new_messages,
                )
                error_count = 0
                to_send = await parse_text(answer)
                new_messages = add_dm_message_to_list(
                    bot,
                    new_messages,
                    author_id,
                    ctn,
                    datetime.now().isoformat(),
                )
                new_messages_raw.append((
                    author_id,
                    ctn,
                    datetime.now().isoformat()
                ))
                new_messages = add_dm_message_to_list(
                    bot,
                    new_messages,
                    bot.user.id,
                    answer,
                    datetime.now().isoformat(),
                )
                new_messages_raw.append((
                    bot.user.id,
                    answer,
                    datetime.now().isoformat()
                ))
                if to_send.strip():
                    if author_id != 0:
                        await message.reply(to_send)
                    else:
                        await message.channel.send(to_send)

                result = await execute_dm_commands(bot, answer, message)
                if not result:
                    break
                prompt = ""
                for res in result:
                    prompt += res + "\n\n"
                ctn = prompt
                author_id = 0

            except errors.ServerError:
                error_count += 1
                if error_count >= 5:
                    new_messages = add_dm_message_to_list(
                        bot,
                        new_messages,
                        author_id,
                        ctn,
                        datetime.now().isoformat(),
                    )
                    new_messages_raw.append((
                        author_id,
                        ctn,
                        datetime.now().isoformat()
                    ))
                    new_messages = add_dm_message_to_list(
                        bot,
                        new_messages,
                        0,
                        "Le serveur de Google peine en ce moment, ou il n'y a plus de crédits : tu n'a pas pu répondre.",
                        datetime.now().isoformat(),
                    )
                    new_messages_raw.append((
                        0,
                        "Le serveur de Google peine en ce moment, ou il n'y a plus de crédits : tu n'a pas pu répondre.",
                        datetime.now().isoformat()
                    ))
                    await message.channel.send(
                        f"{automatic_message}Désolé, mais le serveur de Google peine "
                        "en ce moment, ou il n'y a plus de crédits. "
                        "Veuillez réessayer plus tard !"
                    )
                    break
                continue

    for j, message_raw in enumerate(new_messages_raw):
        author = message_raw[0]
        content = message_raw[1]
        date = message_raw[2]
        add_message(
            message.author.id,
            author,
            content,
            None,
            date,
            True
        )
    new_messages_raw.clear()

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

    await quests_process(bot, message) #processes quests validations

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