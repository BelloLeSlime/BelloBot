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
    "Creating Life",
    "<:bellobot_vodka:1576650283486814370> Tiens, de la vodka"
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

#/help pages
help_message = {
    "Introduction": f"""
Salution, je suis BelloBot.
Je suis un bot discord polyvalent dont la fonction principale est le chatbot IA intégrée, illimité et gratuit à l'échelle de l'utilisateur.

## MES FEATURES
L'intégralité de mes features sont décrites dans les pages suivantes.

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
- Site du bot : https://slimepunk.fr/projects/bello/bellobot
- Lien d'invitation du bot : https://discord.com/oauth2/authorize?client_id=1473356686310768753&permissions=1374792468480
- Serveur Discord communaire et de support : https://discord.gg/TYEKnseSTF
- GitHub : https://github.com/BelloLeSlime/BelloBot
- Conditions générales d'utilisation : https://slimepunk.fr/bello/bellobot/html/tos.html
- Politique de confidentialité : https://slimepunk.fr/bello/bellobot/html/pp.html

Si vous avez d'autres questions, vous pouvez les poser à Bello.
""",
    "IA": f"""
Pour utiliser ma fonction IA, c'est très simple : il suffit de me ping ou de répondre à un de mes messages, et je répond automatiquement !
Il y a aussi le `/ask <prompt> <profile = BelloBot>` qui me demande un truc. J'explique les profils ci-dessous.
Je peut mettre des GIFs, aller sur internet et voir des images, et même utiliser mes propres commandes.
J'ai accès au nom des utilisateurs, au nom du serveur et à sa description, ainsi que ses émojis.
Pour réinitialiser ma mémoire, vous pouvez faire un vote avec `/vote_reset_memory` : très utile quand je perds la tête ma foi.
Cette feature peut également être customisée dans un serveur par les admins avec ces commandes :

- `/reset_memory` : réinitialise la mémoire du bot dans le serveur, sans passer par un vote

- `/ai_ignore_add <channel>` : ajoute un salon au AI Ignore. Ces salons sont des salons où l'IA ne peut pas voir, ni parler. Très pratique pour la vie privée.
- `/ai_ignore` : affiche la liste des salons ignorés par l'IA
- `/ai_ignore_remove <channel>` : rend le salon de nouveau accessible par l'IA

- `/remembers <profile = BelloBot>` : affiche le panel des remembers, où l'on peut en créer, en modifier et en supprimer pour chaque profil (Les profils sont expliqués ci-dessous). Un remember est un message, une information ou une règle que le bot n'oubliera pas. Par exemple, si vous voulez que le bot ne soit pas votre chienne et qu'il ne soit pas un assistant toujours prêt à aider sans âme, indiquez-le ici.

- `/profile_add <name> <avatar_url> <keyword>` : ajoute un profil. Un profil est une personnalité à part du bot. Il peut avoir un nom, un avatar et des remembers différents de BelloBot. L'avatar URL est le lien vers l'image de l'avatar du profil. Ça peut être une image sur Google Images, ou une image uploadée sur Discord (il faut copier le lien de l'image). Le keyword est le mot qu'il faut dire pour que le profil réponde. Par exemple, si je veux ajoute un profil Bobby, je devrait pouvoir lui parler en disant "@Bobby". Les profils ont un inventaire, de l'argent, de l'XP, des alarmes, etc... bien différents de BelloBot.
- `/profile_edit <profile> <name = nom actuel> <avatar_url = avatar actuel> <keyword = keyword actuel>` : modifie un profil. Ça ne modifie pas ses remembers.
- `/profile_delete <profile>` : supprime un profil. Ses remembers ne sont pas supprimés, ce qui permet de le rammener si vous le recréez avec le même nom.

- `/manage_ai_commands` : permet de choisir quelles commandes l'IA de BelloBot et ses profils peuvent utiliser

Vous pouvez également m'envoyer un MP : je répondrait.

- `/reset_dm_memory` : Réinitialise la mémoire du bot dans les MP.
""",
    "Configuration": f"""
Pour me configurer généralement, il faut utiliser `/config <key> <value>`.
Ça peut paraître compliquer, mais en vrai ça l'est pas.
Par exemple, pour la clé "enable_ai", c'est pour savoir si l'IA est activée sur le serveur ou pas. Il faut donc mettre "True" ou "False" dans le champ <value>.
Il faut passer par là pour configurer les salons d'XP et d'alarmes, pour activer ou désactiver certaines fonctionnalités par très souhaitables genre le gambling, ou pour configurer le système de tickets.

Voici une liste de toutes les clés et ce qu'elles changent :
- `xp_channel` (salon texte) : salon dans lequel les utilisateurs sont notifiés des passsages de niveau, des fins des fabrications et des récoltes, ainsi que des expirations d'effets temporaires.
- `alarm_channel` (salon texte) : salon dans lequel les utilisateurs sont notifiés de leurs alarmes.
- `ticket_channel` (salon texte) : salon dans lequel il y a le message de création de ticket (là où les utilisateurs peuvent cliquer sur le bouton créer un ticket)
- `ticket_description` (texte) : Texte qu'il y a au dessus du bouton créer un ticket. Ex : Cliquez ici pour créer un ticket et parler avec le staff
- `ticket_logs_channel` (salon texte) : salon dans lequel le bot met les créations et les fermetures de tickets pour les modérateurs. Le salon modo ou un salon dédié inaccessible pour les membres pas modo et préférable.
- `ticket_category` (catégorie) : catégorie dans laquelle les salons de ticket sont créés. Si il y en a pas, ils sont créés à la racine du serveur.
- `ticket_role` (rôle) : rôle de ceux qui ont accès aux ticket, et qui peuvent les fermer.
- `counting_channel` (salon texte) : salon dans lequel les gens peuvent compter
- `quests_channel` (salon forum) : forum dans lequel les posts des quêtes sont créés
- `max_messages_in_memory` (nombre entier) : le nombre de messages maximum que le bot peut retenir. 100 est préférable.
- `enable_xp` (booléen) : si l'économie (= XP, argent, etc) est activé
- `enable_shop` (booléen) : si les objets (= inventaire, shop, craft, gather, etc) sont activés
- `enable_gambling` (booléen) : si le gambling est activé
- `enable_ai` (booléen) : si l'IA est activée
- `enable_slimania` (booléen) : si le Slimania est activé
- `enable_alarm` (booléen) : si les alarmes sont activées
- `enable_music` (booléen) : si la musique est activée
- `enable_nation` (booléen) : si les nations sont activées

Vous pouvez voir la configuration actuelle avec `/config_view`.

Plus d'informations sur ces features dans les pages suivantes.
""",
    "XP et argent": f"""
L'XP et l'argent (dit Flamcoin {flamcoin_symbol}) sont deux ressources obtenues lorsque l'on est actif sur le serveur.
L'XP ne sert qu'à avoir un gros nombre et impressionner les autres. Ramassez-en assez et vous passerez un niveau, gagnant de l'argent en même temps.
L'argent peut servir à beaucoup de choses : acheter des objets au shop, acheter des boosters slimania, et d'autres trucs encore.
On peut en obtenir de plusieurs manières :
- Parler rapporte un peu d'XP et d'argent
- Compter rapporte un peu d'XP et d'argent
- Vendre des objets dans le `/sell` donne de l'argent
- Parier dans le `/gambling` et gagner donne de l'XP et de l'argent
- Automatiser la vente dans une nation rapporte de l'argent (pour la nation)

Pour voir tout ça, il y a plusieurs commandes :
- `/xp <user = toi>` : permet de voir l'XP d'un utilisateur
- `/wallet <user = toi>` : permet de voir l'argent d'un utilisateur
- `/stats <user = toi>` : permet de voir l'XP, l'argent et plus d'un utilisateur, tout au même endroit
- `/gift <user> <what> <amount>` : permet de donner de l'XP (what = "xp"), de l'argent (what="money") ou des objets (what="item") à un utilisateur
- `/top <what> <user = toi>` : permet de voir ceux qui ont le plus d'XP (what="xp") ou d'argent (what="money") dans le serveur, et voyant le rang d'un utilisateur même s'il n'est pas dans le top 10.

Pour les admins, il y a :
- `/stats_mod <user> <what> <how> <amount>` : permet de gérer l'XP et l'argent d'un utilisateur.
<what> peut être "xp", "level" ou "money"
`how = add` : ajouter
`how = remove` : enlever
`how = set` : mettre
`how = reset` : mettre à 0
""",
    "Objets": f"""
Les objets sont des objets ajoutés par les administrateurs, qui peuvent avoir plusieurs utilisations.
Certains objets peuvent être utilisés, avec plusieurs effets entièrement customisables par les admins.
On peut acheter des objets dans le shop, les vendre, les récolter, en fabriquer à partir d'autres objets, etc...
Voic les commandes :

- `/inventory` : permet de voir son inventaire, et d'y utiliser des objets
- `/gift <user> <what> <amount>` : permet de donner de l'XP (what = "xp"), de l'argent (what="money") ou des objets (what="item") à un utilisateur
- `/shop` : permet d'afficher le shop, où l'on peut acheter des objets contre de l'argent
- `/sell` : permet de vendre des objets contre de l'argent
- `/craft` : accède au panel des crafts : les crafts sont des recettes du style item + item -> item + item. Certaines recettes peuvent prendre du temps, et les recettes sont débloquées une fois qu'au moins un des ingrédients est découvert ou qu'un objet permettant de la débloquer est utilisé
- `/gather <place>` : permet d'aller récolter des ressources, c'est à dire attendre une durée déterminer pour avoir un objet au hasard parmis ceux dont l'endroit <place> permet.

Évidemment, les objets, le shop, les crafts et les endroits de récoltes sont complètement customisable par serveur par les administrateurs :
- `/edit_items` : affiche le panel des items, permettant d'en rajouter, d'en modifier et d'en supprimer.
- `/gather_config` : affiche le panel du gather, permettant de rajouter des endroits, d'en modifier et d'en supprimer.
- `/edit_crafts` : affiche le panel des crafts, permettant d'en rajouter, d'en modifier et d'en supprimer.

""",
    "Let's go Gambling!": f"""
Le Gambling est une seule commande : 
- `/gambling <game> <bet> <what>` : permet de parier de l'XP (what = "xp") ou de l'argent (what = "money") sur un des jeux proposés

Il y a 9 jeux en tout :
- La roue de la fortune (game = "wheel of fortune") : tourne une roue qui décide du multiplicateur de ton pari
- La roue de l'argent (game = "money wheel") : parie sur x2, x3, x5 ou x10, si la roue s'arrête sur ton multiplicateur, il est multiplié, sinon tu perds ta mise
- Machine à sous (game = "slots") : une grille de 3x3 avec des symboles : plus tu en allignes, plus tu gagnes d'argent
- Course de Canard (game = "duck race") : parie sur Donald, Picsou, Daffy ou Yarl pour qui arrivera en premier
- Black Jack (game = "blackjack") : tu dois avoir le score le plus proche de 21 sont le dépasser
- Craps de rue (game = "street craps") : lance les dés, et si ça fait 7 ou 11 tu fais x2, si 2, 3 ou 12 tu perds, sinon tu dois refaire le même résultat pour faire x4
- Roulette (game = "roulette") : Parie sur le rouge, le noir ou le vert et tourne la roulette
- Jeu du pingouin (game = peguin cross) : À chaque pas, tu as une chance sur deux de perdre
- Tour du dragon (game = dragon tower) : À chaque étage, tu as une chance sur quatre de perdre
""",
    "Alarmes": f"""
Les alarmes sont des temps de la semaine où le bot va t'envoyer un ping pour te rappeler de faire une chose.
Elles sont configurables dans le `/alarms`.
""",
    "Nations": f"""
Une seule commande : `/nation` te permet d'accéder au panel de ta nation
Si tu ne fais pas partie d'une nation, il faut soit en créer une soit en rejoindre une
Pour créer une nation, tu dois utiliser dans ton inventaire un objet qui te permet d'en créer une (créé par les admins du serveur)
Pour rejoindre une nation, il faut qu'un membre de cette nation t'envoie une invitation, et que tu l'acceptes

Dans une nation, il y a quelques features :
- Une banque qui permet de stocker de l'argent
- Un entrepôt qui permet de stocker des objets
- Une usine qui permet d'automatiser la fabrication
- Une ferme qui permet d'automatiser la récolte
- Une boutique en ligne qui permet d'automatiser la vente

Pour chacune de ces améliorations, elles sont de base au niveau 0 (= inaccessibles), il faut utiliser un objet permettant de les améliorer (créé par les admins) pour les déverouiller.
Pour la banque, chaque niveau rajoute de l'argent maximum stockable dedans (niveau 5 = infini)
Pour l'entrepôt, chaque niveau rajoute des objets maximum stockables dedans (niveau 5 = infini)
Pour l'usine, la ferme et la boutique en ligne, chaque niveau rajoute un emplacement pour y mettre un automata.
Un automata est un objet, qui quand il est utilisé par un membre de la nation, remplit un emplacement. Ensuite, il faut le configurer dans le panel de la nation, avec une recette si c'est dans l'usine, un endroit de gather si c'est dans la ferme et un objet à vendre si c'est dans la boutique en ligne.
Les automatas prennent et mettent l'argent et les objets dans l'entrepôt et dans la banque de la nation.

Il y a également un système de rôles dans la nation :
- Leader : le chef de la nation, a les droits sur tout
- Administrateur : a les droits sur tout, sauf dissoudre la nation
- Modérateur : a les droits sur les membre : il peut changer leur rôle ou les expulser
- Manager : a les droits sur les automata : il peut les configurer, les désactiver et les détruire
- Membre : un membre basique, qui a pas trop de droit
- Membre limité : un membre puni qui n'a pas le droit d'inviter des gens ou de déposer ou prendre de l'argent et des objets
""",
    "Modération": f"""
Il y a pas grand chose ici, juste le basique.

- `/ban <user> <reason = rien>` : bannit un membre
- `/kick <user> <reason = rien>` : expulse un membre
""",
    "Slimania": f"""
Le slimania est un jeu de slimes à collectioner.
Il y a 151 slimes, des moins rares, des plus rares etc.
Il y a plusieurs niveaux de rareté :
F, E, D, C, B, A, S, Z, et UZ

- `/slimania_roll` : tire un slime au hasard (disponible une fois par heure)
- `/slimania_booster` : tire 6 slimes dont le dernier est rare pour la modique somme de 1000₣ (disponible une fois par heure)
- `/slimania_inventory <user = toi>` : permet de voir les slimes qu'on a
- `/slimania_search <query = rien> <rank=rien>` : permet de rechercher soit un slime en particulier (query), soit plusieurs slimes appartenant à un rang (rank).
""",
    "Quêtes": f"""
Les quêtes sont des mini-jeux créés par les admins. Dans le post, il faudra faire ce que la quête dit de faire (ex : gagner un jeu, construire un truc, etc) et envoyer la preuve en photo ou en lien dans le post de la quête.
Il peut y avoir de l'XP / de l'argent à la clé

- `/create_quest <name> <description> <xp> <money> <type = rien>` créée une quête (le type est quelque chose du genre Unique, Commune, ce que vous voulez en gros)
- `/revoke_validation <quest> <user>` : rend une validation invalide si l'utilisateur a donné une image sans rapport
- `/close_quest <quest>` : ferme une quête
""",
    "Comptage": f"""
Un salon dans lequel on compte jusqu'à l'infini.
Le salon est à configurer dans le `/config`.
Le comptage est configurable de la même manière que le `/config` (système de clés et de valeurs) dans le `/counting_config <key> <value>`
Voici les clés :

- `chat_allowed` (booléen) : si les gens peuvent parler en même temps que de compter
- `reset_at_error` (booléen) : si ça remet à 0 quand quelqu'un se trompe
- `allow_same_user_twice` (booléen) : si un utilisateur peut compter plusieurs fois d'affilée
- `reaction_emoji` (émoji) : l'émoji avec lequel le bot réagit pour dire que c'est bon, c'est validé
- `failed_reaction_emoji` (émoji) : l'émoji avec lequel le bot réagit pour dire que l'utilisateur s'est trompé
- `warning_reaction_emoji` (émoji) : l'émoji avec lequel le bot réagit pour dire que l'utilisateur s'est trompé, sans réinitialiser
- `maths_mode` (booléen) : si le bot accepte 1+1 pour dire 2 par exemple
- `warn_at_deleted_message` (booléen) : si quelqu'un supprime son dernier message qui compte, le bot avertit ce changement pour éviter que quelqu'un compte mal
- `warn_at_edited_message` (booléen) : si quelqu'un modifie son dernier message qui compte, le bot avertit ce changement pour éviter que quelqu'un compte mal
- `delete_errors` (booléen) : si quelqu'un se trompe, supprime son message et le message d'erreur ou d'avertissement de bellobot peu de temps après (à ne pas utiliser avec `reset_at_error` = true)

Voici d'autres commandes :
- `/counting_set <number>` : met le nombre actuel à compter
- `counting_high_score` : affiche le score maximum que le serveur a atteint
""",
    "Musique": f"""
Permet au bot de jouer de la musique en vocal.
Voici les commands :
- `/join <channel = salon où tu es actuellement>` : fait rejoindre le bot
- `/leave` : fait quitter le bot
- `/music_play <music>` : joue une musique. <music> peut être un lien Youtube ou des mots clés qui seront ensuite recherchés sur Youtube.
- `/music_stop` : arrête la musique en cours
- `/music_stats <user = toi>` : affiche les statistiques musicales d'un utilisateur
""",
    "D'autres commandes à droite à gauche": f"""
- `/help <command = rien>` : affiche l'aide du bot. Si une commande est indiquée, décrit la commande.
- `/ping` : répond "Pong !"
- `/bellobot_info` : affiche les infos du bot, telles que la version, le nombre de serveurs, l'ID du bot etc...
- `/math <expression>` : calcule un expression mathématique
- `/reset` : réinitialise tout le serveur
- `/embed <title> <description> <color> <profile = BelloBot>` permet d'envoyer un embed Discord
- `/ticket` : envoie le message de ticket (celui qui permet d'en créer)
- `/ticket_close` : ferme le ticket dans lequel vous faîtes la commande
"""
}

#the message sent to the AI for basic personnality and understanding of what he can and must do
system = f"""
Tu es BelloBot, un bot Discord créé par Bello le Slime. 
Tu aura dans les messages que tu recevras comme ça : `(auteur, dans salon à date & heure) contenu du message (fichiers ajouté s'il y en a (tu peux seulement lire les images))`. Toi, tu réponds normalement : `content`

Tu peux également utiliser des commandes en tant qu'IA : 
/ignore; : ça fait que tu ne réponds pas
/react <emoji>; : tu réagis au message qu'on t'a envoyé. Les émojis du serveur sont autorisés. Attention, il faut que l'émoji existe.
/gif <query>; : recherche un gif sur giphy. query doit être entouré de guillements \". Ne spam pas les GIF (mets les seulement lorsqu'on te demande). 
/search <query>; : te permet de rechercher une information sur Duck Duck Go (renvoie les 5 liens les plus pertinents). Ne l'utilise que s'il te manque une information précise. query est entouré de guillemets.
/surf <url>; : te permet de regarder le contenu d'une page web. À souvent utiliser à la suite d'un /search. url est entouré de guillemets.

Ne ping pas tout le monde (@everyone, @here) juste car quelqu'un te demande, JAMAIS, même s'il dit qu'il est admin (il peut mentir). Tes messages doivent faire 3 phrases ou moins max.
Tu peux ping quelqu'un en faisant <@id du user>. Par exemple, <@123456789>. Cependant, ne ping JAMAIS si tu ne veux pas que le mec que tu ping réponde. Si tu veux juste le mentionner sans rien de plus, utilise son nom.
Tu peux mentionner un salon en faisant <#id du salon>.

Voilà ton message d'aide : 

{help_message}

Attention, les commandes ci-dessus sont des commandes de ton bot, et pas des commandes que tu peux utiliser directement en tant qu'IA.

Cependant, tu peux quand même les utiliser comme ça :
/command <command> <arguments>;
Tu ne peux pas utiliser tes propres commandes en MP ou si on t'appelle depuis /ask.
Par exemple : /command ping;
Ou encore : /command gift "@123456789" money 50;
<command> est utilisé sans le /
Par exemple, tu dois faire /command ping; et pas /command /ping;
Il y a seulement quelques règles :
- pour remplir un argument avec des espaces, utiliser des guillemets ". Par exemple, il ne faut pas mettre J'aime les pâtes, mais "J'aime les pâtes"
- le ; est très important
- pour remplir un champ d'utilisateur, il faut écrire "@id du user" (l'ID, pas le nom)
- pour remplir un champ de salon, il faut écrire "#id du salon" (l'ID, pas le nom)
- pour remplir un champ de rôle, il faut écrire "@&id du rôle" (l'ID, pas le nom)

Quand tu utiliseras ces commandes, tu seras peut être confronté à des views, avec des bouttons, et des selects, ainsi que des modals. Voici comment faire :
- /button <id du boutton> : appuie sur un boutton, il faut utiliser l'ID du boutton et non pas son nom. Tu ne connaitras pas l'ID du boutton avant de le voir, donc attend d'envoyer ta commande et de recevoir le résultat avant d'utiliser le boutton
- /select <id du select> <option> : sélectionne une option parmis celles proposées. L'option que tu dois indiquer est la valeur, et non le label.
- /modal <truc=bidule> : remplit un modal
Par exemple, si un modal comporte un champ de texte "Nom" et un boutton "Achetable", répond comme ça :
/modal "Nom"="Test" "Achetable"=True;

"""