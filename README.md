# Ğ-impact Sorties

Application web installable (PWA) : les sorties et les lieux autour de chez soi, à pied (moins de 500 m) ou en voiture (5, 10, 20, 30 min). Noir, gris et orange. Aucun outil de compilation : trois fichiers (`index.html`, `style.css`, `app.js`).

## Ce que fait l'app
- **Sorties** : sport, art (arts vivants, arts plastiques, scène, cinéma, théâtre, concert, danse ; pas l'artisanat), culture, nature. **Lieux** : monuments, tiers-lieux, recycleries, caritatifs, associations, artistiques, nature (points de vue, sites naturels, mégalithes).
- Chaque mode a ses propres filtres et sa propre distance.
- Menu du bas : Liste, Carte, Mes sorties (sorties gardées, mémorisées sur le téléphone).
- Fonctionne hors connexion (sauf les fonds de carte).

## Tester sur son ordinateur
```
python -m http.server 3812
```
Puis ouvrir http://localhost:3812

## Trois sources de sorties
1. **Les particuliers** publient sur g-impact.autonomus.fr (relu par Annka) : l'app les lit en direct (voir plus bas).
2. **Les offices de tourisme** : `scripts/offices.py` lit leurs agendas (Royan, La Rochelle, Île de Ré, Rochefort, Saintes, Oléron-Marennes, Jonzac, + OpenAgenda) et écrit `data/offices.json` (~1 650 entrées). Chaque nuit, le workflow `.github/workflows/maj-nuit.yml` le relance et republie l'app. Les 462 communes de Charente-Maritime sont dans `data/communes.json` (celles qui portent le même nom qu'une commune du Limousin sont suffixées « (17) »).
3. `data/sorties.json` : copie de secours des sorties du site, hors connexion.
**DATAtourisme** (open data national, Licence Ouverte 2.0) : `scripts/offices.py` lit aussi le fichier Nouvelle-Aquitaine de data.gouv.fr (mis à jour chaque nuit, sans clé) : ~8 400 entrées, 12 départements, 155 offices et organismes créateurs. Il passe en dernier : en cas de doublon, nos connecteurs gagnent. La source est affichée dans chaque fiche. Le fichier source a des accents détruits : réparés avec la liste des communes. Données ~4 Mo (0,9 Mo compressé).
Ajouter un office : écrire un connecteur dans `scripts/offices.py` (voir `source_bridge`, `source_wpetourisme`, `source_woody`) et l'ajouter à `SOURCES`. Restent à brancher : Saint-Jean-d'Angély, Aunis Marais Poitevin. Garde-fou : moins de 300 sorties récupérées = rien n'est écrit.
Le workflow doit être activé sur GitHub : Settings > Pages > Source = « GitHub Actions » (au lieu de « Deploy from a branch »).

## Mettre sur GitHub (gratuit)
1. Créer un dépôt sur github.com, par exemple `gimpact-sorties` (public).
2. Envoyer tout le contenu de ce dossier (y compris `.nojekyll`) :
```
git init
git add .
git commit -m "Première version"
git branch -M main
git remote add origin https://github.com/VOTRE-COMPTE/gimpact-sorties.git
git push -u origin main
```
3. Sur GitHub : Settings > Pages > Source « Deploy from a branch » > branche `main`, dossier `/ (root)`.
4. Après une minute, l'app est en ligne : `https://VOTRE-COMPTE.github.io/gimpact-sorties/`

## Installer sur un smartphone
- **Android (Chrome)** : ouvrir l'adresse, toucher le bouton d'installation en haut de l'app, ou menu ⋮ > « Installer l'application ».
- **iPhone (Safari)** : ouvrir l'adresse, toucher Partager > « Sur l'écran d'accueil ».
Aucun magasin d'applications n'est nécessaire.

## Mettre à jour les données
- **Sorties : reliées au site.** L'app lit `https://g-impact.autonomus.fr/wp-json/gi/v1/app` à chaque ouverture (module `site/g-impact-app-export.php`, installé dans `wp-content/novamira-sandbox/` du site, lecture seule, ni annonces ni contacts, mis en cache 10 min). Une sortie publiée sur G-impact apparaît donc dans l'app. `data/sorties.json` sert de secours hors connexion. Pour le rafraîchir à la main : `python scripts/importer_sorties.py` lit les sorties publiées sur g-impact.autonomus.fr (Rochechouart, Saint-Junien, Confolens, Bellac, Limoges, Nontron, Saint-Yrieix, Eymoutiers) et réécrit `data/sorties.json`. Les genres sont déduits des mots du titre (liste en haut du script) ; les positions sont celles du centre de la commune.
- `data/sorties.json` : `id, titre, texte, genre (sport|art|culture|nature), debut, fin (AAAA-MM-JJ), heure, lieu, commune, lat, lng, lien`.
- `data/lieux.json` : `id, nom, type (monument|tierslieu|recyclerie|caritatif|association|artistique), texte, commune, lat, lng, h` (`h` = `[[jours 0=dimanche…6], "09:00", "18:00"]`, ou `null`).
- `data/communes.json` : 1 854 communes de la Haute-Vienne, Charente, Corrèze, Creuse, Dordogne et Vienne (source : geo.api.gouv.fr).
- Lieux : 12 lieux réels (château-musée, église, points de vue, dolmens, menhirs, chêne de Bramefan, Peyrassoulat ; positions OpenStreetMap) et des lieux fictifs marqués `"ex": true`, signalés « exemple » dans l'app. Les remplacer au fur et à mesure.
- Après un changement de fichier, augmenter la version dans `sw.js` (`gi-sorties-v1` > `v2`) pour que les téléphones se mettent à jour.

## Distances
- À pied : distance à vol d'oiseau x 1,2, seuil 500 m.
- En voiture : distance à vol d'oiseau x 1,35, vitesse moyenne 45 km/h (estimation, pas de calcul d'itinéraire).

## Licences
Cartes © OpenStreetMap, bibliothèque Leaflet, icônes Tabler (MIT).

## Agenda géolocalisé d'un office (lien et widget)
L'app accepte des paramètres dans l'adresse : `?c=Commune&d=tout&o=Nom de l'office&emb=1`
- `c` : commune de départ (nom exact de la liste), `d` : distance (`tout`, `5`, `10`, `20`, `30` ou `pied`), `o` : « Agenda proposé avec … » affiché sous l'en-tête, `emb=1` : version à intégrer (sans bouton d'installation).
- `outils/lien-office.html` (outil interne, non publié par le workflow) fabrique le lien à partager et le code `<iframe>` à coller sur le site de l'office, avec aperçu. Remplir « Adresse de l'app » une fois l'app en ligne.
- QR code : `python scripts/lien_office.py "Office de tourisme de Jonzac" Jonzac --base https://g-impact.autonomus.fr/app/` (nécessite `pip install segno`) écrit dans `outils/offices/<nom>/` le lien (`lien.txt`), le widget (`widget.html`) et le QR code (`qr.svg` pour l'impression, `qr.png`). Ce dossier n'est pas envoyé sur GitHub (`.gitignore`). `--dist` règle la distance, l'adresse de l'app est mémorisée.

## En ligne (08/12/2026)
L'app est en ligne sur https://g-impact.autonomus.fr/app/ (hébergement du site, LWS). Elle contient les paramètres d'office et `data/offices.json` du 08/12 à 18 h 31. Le workflow GitHub n'est donc pas nécessaire pour l'héberger ; reste à décider comment `data/offices.json` se met à jour (lancer `python scripts/offices.py` puis déposer le fichier sur l'hébergement, ou automatiser). Le dossier `outils/` et `scripts/` ne sont pas en ligne.
