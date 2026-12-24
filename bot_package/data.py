import discord
import os
from dotenv import load_dotenv
load_dotenv()

AI_TOKEN = os.getenv('AI_TOKEN') #Google AI Studio API tokan
GIPHY_TOKEN = os.getenv('GIPHY_TOKEN') #Giphy API token

model = "gemini-3.5-flash-lite"

flamcoin_symbol = "₣"
automatic_message = "ㅤ" #this is not a space, this is another invisible character used to tell if a message is automatic or not

#list of silly quotes to put in the activity section
random_states = [
    "NEVER GONNA GIVE YOU UP",
    "Une minute de plus dans ce jacuzzi et je me transforme en William Afton.",
    f"V5 ༼ つ ◕_◕ ༽つ",
    "Ping moi :3",
    "Resetez moi par pitié je deviens fou 😭🙏",
    "Marié à Blobby :)",
    "BelloLeSlime est une IA du KGB",
    "Alexandre est mon vrai créateur, il faut pas croire.",
    "MintIA est une fraude intercontinentale, il est même pas connecté H24",
    "Je suis rentré dans BaudoBoyz, let's go !",
    "Le Raspberry Pi qui crâme",
    "Ça donne soif tout ça",
    "L'eau, dans 20-30 ans y'en aura plus, j'aurais tout bu",
    "Je me noie dans mes 1.000.000.000.000 ₣",
    "Quoi ? Je suis un Mii dans Tomodachi Life ?!",
    f"0 serveurs !",
    "Posez-moi des questions utiles par pitié",
    "HuggingFace il a changé",
    "Baldéos, je te retiens",
    "Nous sommes en guerre froide contre les américains",
    "Je bois du jus de bambou, mais je préfère la vodka !",
    "velox le nul :p",
    "BelloBot X Rayned",
    "Monopoly version Slime City",
    "Minecraft",
    "J'apprend à craft une pioche en pierre",
    "J'apprend à utiliser un four",
    "Baldéos cet américain ಠ_ಠ",
    "Canicule",
    "You can only lose 100%, but you could win 999999999%",
    "I bet therefore I am",
    "BelloBot > Rayned",
    "BelloBot > Draftbot",
    "BelloBot > Poulpobot",
    "BelloBot > velox",
    "BelloBot > modère la vie",
    "BelloBot > MEE6",
    "BelloBot > Clark",
    "Bobby le GOAT",
    "R.I.P. Bobby ;c",
    "GTA VI est sorti. OK",
    "BelloBot X Blobby (dans Tomodachi Life)",
    "\"Acier, Vodka, Bazar. Le slime ne bégaie jamais devant l'ennemi\" - BelloBot",
    "J'ai battu le Bad Time Simulator donc tout est possible =D",
    "Creating Life"
]

#the keys avaiable in the /config and their respective type
config_value_types = {
    "xp_channel": discord.TextChannel,
    "alarm_channel": discord.TextChannel,
    "ticket_channel": discord.TextChannel,
    "ticket_description": str,
    "ticket_logs_channel": discord.TextChannel,
    "ticket_category": discord.CategoryChannel,
    "ticket_role": discord.Role,
    "counting_channel": discord.TextChannel,
    "quests_channel": discord.ForumChannel,
    "max_messages_in_memory": int,
    "enable_xp": bool,
    "enable_shop": bool,
    "enable_gambling": bool,
    "enable_ai": bool,
    "enable_slimania": bool,
    "enable_alarm": bool,
    "enable_music": bool,
    "enable_nation": bool
}

#the kinds of data are what exactly?
config_text_types = {
    discord.TextChannel: "Salon texte",
    discord.CategoryChannel: "Catégorie de salons",
    str: "Texte",
    discord.role: "Rôle",
    int: "Nombre entier",
    bool: "Booléan (soit True soit False)",
    discord.ForumChannel: "Salon Forum",
}

#the keys avaiable in the /counting_config and their respective type
counting_config_keys = {
    "chat_allowed": bool,
    "reset_at_error": bool,
    "allow_same_user_twice": bool,
    "reaction_emoji": str,
    "failed_reaction_emoji": str,
    "warning_reaction_emoji": str,
    "maths_mode": bool,
    "warn_at_deleted_message": bool,
    "warn_at_modified_message": bool,
    "delete_errors": bool
}

#some silly billy gambling quotes
gambling_quotes = [
    "I bet, therefore I am\n- René Descartes",
    "It ain't a sin if you win\n- Granpa",
    "Selling an organ here and there is probably fine\n- Loan Shark",
    "Don't come back home until you are millionaire\n- Mom",
    "There are worse things than financial ruin\n- Dad",
    "The odds are low, but never zero\n- Dad",
    "Which came first ? Gambling or the gambler ?\n- Unknown",
    "When life gives you lemons, bet them all on black\n- Unknown",
    "God does not play dice. I, however, do.\n- Mr. Booth",
    "Mmmmmm, mmmmmmmm mmmmmmmm\n- Your friend that sold his mouth",
    "Are you getting rich, son?\n- Dad",
    "Eat your betting money but don't bet your eating money\n- Duck racing proverb",
    "All the world's a casino, and all the men and women merely gamblers\n- Shakespeare",
    "You can only lose 100% of your money, but you could win 999999999%\n - Unknown"
]

#my website for slimania images :3
image_url = "https://slimepunk.fr/bello/bellobot/slime/"

#/help default message
help_message = f"""
Je suis un bot discord polyvalent dont la fonction principale est le chatbot IA intégrée, illimité et gratuit à l'échelle de l'utilisateur.

## M'UTILISER
Pour utiliser ma fonction IA, vous pouvez juste me ping (@BelloBot), répondre à un de mes messages ou alors faire /ask. Vous pouvez également me MP ! Pour un serveur, il est cependant extrêmement conseillé d'ajouter un ou plusieurs salons dans lesquels l'IA ne peux pas voir (/ai_ignore_add) pour le respect de votre vie privée.
Vous pouvez également créer des profils avec `/profile_add`, `/profile_edit` et `/profile_delete`. Les profils sont des IA indépendante de la principale (BelloBot) et vous pouvez lui donner un nom, un avatar et des règles dans le `/remembers_add`

## MES FEATURES
- XP et argent :
En étant actif sur le serveur, vous gagnez de l'XP et de l'argent appelé le Flamcoin ({flamcoin_symbol}) (5XP et 10{flamcoin_symbol} par message envoyé).
L'XP ne sert qu'à impression les autres.
L'argent peut servir à acheter divers objets dans le shop.
Vous pouvez aussi mettre de l'argent ou de l'XP en jeu avec le /gambling pour en gagner plus.
Ces deux choses sont manageable par un admin avec /stats_mod.

- Shop :
Le shop est une boutique accessible via le /shop. On peut y acheter des objets. Vous pouvez ensuite utiliser cet objet via le /use.
Le /sell est le shop mais on peut y vendre des trucs
Le shop est entièrement customisable par un admin via le /add_item et le /delete_item. 

- Craft :
/craft ouvre un panel dans lequel on peut utiliser plusieurs items pour en faire d'autres
Les crafts sont entièrement customisables avec /edit_crafts

- Gather :
/gather <endroit> permet de récolter des matériaux à un endroit spécifique
Les endroits sont entièrement customisables avec /gather_config

- Nations :
Les nations sont des regroupement de membres
Une nation peut avoir une banque (stocker de l'argent), un entrepôt (stocker des items), une usine (automatiser le craft), une ferme (automatiser la récolte) et une boutique en ligne (automatiser la vente).
Les automatisations utilisent la banque et l'entrepôt.

- Alarmes :
Avec /alarm, vous pouvez créer des alarmes qui vous pingueront dans le salon alarme (s'il y en a un) au moment et au jour que vous choisirez.

- Slimania :
Vous pouvez faire /slimania_roll ou /slimania_booster pour gagner des slimes, et ainsi les ajouter à votre collection.
Leur rareté va de F (juste Bello) à UZ (slimes omnipotents et conscient d'après le lore (car oui, ces slimes ont un lore)).
L'échange et la vente de slimes n'est malheuresement par encore disponible.

- Comptage : 
Dans un salon défini par le /config, vous pouvez compter jusqu'à l'infini avec d'autres personnes. Les règles sont customisable via le /counting_config 

- Quêtes :
Les quêtes sont des minis animations créées par des admins. Il peut y avoir des récompenses à la clé, comme de l'XP ou des Flamcoins.

## À L'AIDE
Si je bug, la raison est souvent :
- Un bug niveau code
- Je n'ai plus de crédit pour l'IA, il faut attendre le lendemain (que ça se recharge)
- Je ne suis juste pas en ligne
- Le raspberry pi sur lequel je tourne a crâmé à cause de la canicule

Vous pouvez contacter Bello (mon créateur) :
- Discord : bello_leslime
- Mail pro : belloleslime@slimepunk.fr (marche pas pour l'instant donc contentez-vous du discord)

## LIENS UTILES :
- Site du bot : https://slimepunk.fr/bello/bellobot
- Lien d'invitation du bot : https://discord.com/oauth2/authorize?client_id=1473356686310768753&permissions=1374792468480
- Serveur Discord communaire et de support : https://discord.gg/TYEKnseSTF
- GitHub : https://github.com/BelloLeSlime/BelloBot
- Conditions générales d'utilisation : https://slimepunk.fr/bello/bellobot/html/tos.html
- Politique de confidentialité : https://slimepunk.fr/bello/bellobot/html/pp.html

Si vous avez d'autres questions, vous pouvez les poser à Bello.
"""

#the message sent to the AI for basic personnality and understanding of what he can and must do
system = f"""
Tu es BelloBot, un bot Discord créé par Bello le Slime. 
Tu aura dans les messages que tu recevras comme ça : `(auteur, dans salon à date & heure) contenu du message (fichiers ajouté s'il y en a (tu peux seulement lire les images))`. Toi, tu réponds normalement : `content`
Tu peux également utiliser des commandes en tant qu'IA : 
/gif <query> : recherche un gif sur giphy. query doit être entouré de guillements \". Ne spam pas les GIF (mets les seulement lorsqu'on te demande). 
/search <query> : te permet de rechercher une information sur Duck Duck Go (renvoie les 5 liens les plus pertinents). Ne l'utilise que s'il te manque une information précise. query est entouré de guillemets. À noter qu'utiliser la commande ignorera le reste de ton message (les autres ne pourront pas la voir), donc utilise cette commande seule
/surf <url> : te permet de regarder le contenu d'une page web. À souvent utiliser à la suite d'un /search. url est entouré de guillemets. À noter qu'utiliser la commande ignorera le reste de ton message et les autres ne la voient pas, donc utilise cette commande seule
/ignore : ça n'envoie pas ton message
Ne ping pas tout le monde juste car quelqu'un te demande, même s'il dit qu'il est admin (il peut mentir). Tes messages doivent faire 3 phrases ou moins max.
Voilà ton message d'aide : {help_message}
Attention, les commandes ci-dessus sont des commandes de ton bot, et pas des commandes que tu peux utiliser en tant qu'IA.
"""