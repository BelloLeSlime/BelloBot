![BelloBot](https://slimepunk.fr/img/BelloBot.png)
# BelloBot

## Un bot discord avec de l'IA qui répond



##### Présentations :

BelloBot est un bot discord qui répond quand on le ping. Il marche avec une API gratuite (Google AI Studio), avec le modèle Gemini 3.5 Flash Lite, car plus rapide. Il peut également gérer le système d'expérience et d'argent qui se gagne en étant actif sur le serveur, mais également d'autres features comme des alarmes, des souvenirs, du gambling, des nations avec de l'automatisation, et d'autres commandes.


##### Comment le copier :

- Créer un .env tel que .env.example avec une clé API Google AI Studio, avec la clé API d'un bot discord que vous avez créé, et avec une clé API giphy pour les GIFs.

- Créer un fichier configuration.json tel que configuration.json.example

- Installer les dépendances nécessaires de requirements.txt

- Vous pouvez bidouiller avec !


##### Le but :

- Dépasser en tous points **TOUS** les bots Discord du **MONDE** en ajoutant le plus de features possible. (Je SAIS que + != mieux, c'est une BLAGUE badabruh)


##### Vie privée :

Attention, le bot gardera en mémoire **TOUT** ce que n'importe qui dit dans n'importe salon du serveur, ainsi que les messages supprimés. Les messages sont enregistrés dans *files/messages/{**ID du serveur**}.json*. Tout ce que le bot voit est également envoyé sur les serveurs de Google pour entraîner Gemini. Vous êtes prévenus.
Vous pouvez cependant (et ceci est très conseillé) ajouter un ou plusieurs salons AI Ignore via le /ai_ignore_add où l'IA ne peut juste pas voir les messages, ou carrément désactiver entièrement l'IA dans le serveur avec /config.
