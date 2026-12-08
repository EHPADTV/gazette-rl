# La Gazette de l'EHPAD · Édition spéciale Rocket League

Gazette Discord de la scène e-sport Rocket League, séparée de la gazette des actus du monde,
avec le même style (vert EHPAD, bandeau rouge, croix de pharmacie).

## Ce qu'elle publie
**Trois éditions par jour**, comme la gazette des actus : 7 h, 13 h et 19 h (réglable dans `heures_editions`).
Chaque édition reprend tout depuis la précédente : celle de 7 h couvre la nuit, de 19 h à 7 h.
- **Les résultats** depuis la dernière édition, **le tableau** (victoires / défaites) des compétitions
  en cours, **le programme** des prochaines 24 h et **le mercato**. Tout vient de Liquipedia.
- **Dans la presse** : seulement les actus **confirmées**, c'est-à-dire reprises par au moins
  2 médias fiables différents (ou publiées par un compte officiel, ou transfert validé sur Liquipedia).
  Les rumeurs (« selon nos sources », « pourrait rejoindre »…) et les sites inconnus sont écartés.
- Sous l'image : un encart cliquable par grosse info (résumé + lien vers chaque média),
  et un sommaire avec les liens Liquipedia de chaque compétition et de chaque transfert.

**Flashs (désactivés)** : avec `flash.actif` à `true` et une vérification toutes les heures
(`cron: "3 * * * *"` dans le workflow), les infos importantes partent aussi entre deux éditions.

**Les pages (3 au maximum)** :
- **Page 1, le sommaire** : résultats, tableau, programme, mercato, et « Dans la presse » avec les titres
  des actus confirmées et la page où les lire.
- **Page 2 (et 3 si besoin), la presse en détail** : chaque actu confirmée développée, avec la photo
  et le début de l'article lui-même (traduit en français s'il est en anglais). Rien n'est inventé :
  le texte vient de l'article, et les liens vers les articles complets sont sous la gazette.
- Un jour très chargé, les résultats peuvent aussi déborder sur la page 2.

## Réglages (config.json)
- `equipes_suivies` : équipes marquées d'une croix rouge, et dont chaque résultat part en flash.
- `liquipedia.tiers_max` : 1 = seulement les plus grosses compétitions, 2 = un peu plus large.
- `flash.actif` : `true` pour activer les flashs (voir plus haut). `flash.tiers_max` : compétitions qui ont droit au flash.
- `verification.articles_detailles` : nombre maximum d'actus développées en page 2.
- `verification.sources_minimum` : nombre de médias différents pour valider une actu.
- `verification.afficher_rumeurs` : `true` pour ajouter un encadré « Ça jase au réfectoire » (non confirmé).
- `comptes_officiels.flux` : flux RSS gratuits de comptes officiels, par exemple Bluesky :
  `{"nom": "Karmine Corp", "url": "https://bsky.app/profile/NOM-DU-COMPTE/rss"}`
- `noms_editions`, `sous_titre`, `pied` : les textes maison.

## Secrets GitHub
- `DISCORD_WEBHOOK_RL` : le webhook du salon Discord de la gazette Rocket League.
- `LIQUIPEDIA_API_KEY` : clé gratuite, à demander sur https://liquipedia.net/api

Le dépôt doit être **public** : Liquipedia ne donne sa clé gratuite qu'aux projets dont le code est ouvert (licence MIT dans le fichier LICENSE).
