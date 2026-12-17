# Éditeur PDF — V0.40

Un éditeur PDF qui fonctionne entièrement sur votre ordinateur, avec un thème sombre.

**Lancer l'application :** `dist\EditeurPDF.exe`. Vous pouvez copier ce fichier n'importe où : il fonctionne seul.
Vous pouvez aussi faire glisser un PDF sur l'exécutable ou dans la fenêtre.

## Fonctions

| Outil | Utilisation |
|---|---|
| Sélection (V) | Cliquez sur un élément pour le sélectionner, glissez pour le déplacer, utilisez la poignée pour le redimensionner. Double-clic pour modifier, Suppr pour effacer. |
| Remplir (F) | Cliquez sur un champ pour le remplir, cocher une case ou choisir une option. |
| Modifier texte (E) | Survolez le texte existant et cliquez dessus pour le remplacer. Laissez le champ vide pour supprimer le texte. |
| Ajouter texte (T) / Date (D) | Cliquez à l'endroit voulu. |
| Signature (S) | Dessinez votre signature, tapez-la ou importez une image. Elle est gardée pour les prochaines fois. |
| Image, Crochet ✓, Croix ✗ | Cliquez pour placer l'élément, ou glissez pour choisir sa taille. |
| Champ texte, Case à cocher, Choix unique (radio), Liste déroulante, Liste de choix | Créez de vrais formulaires PDF remplissables. |
| Surligner, Souligner, Barrer, Note, Crayon | Annotations. |
| Rectangle, Ellipse, Ligne, Flèche | Formes. Réglez la couleur, l'épaisseur et le remplissage dans la barre de style. |
| Effacer zone / Caviarder | Le contenu de la zone est supprimé définitivement (fond blanc ou bloc noir). |
| Pages (panneau de droite) | Pivoter, déplacer, insérer une page blanche, insérer un autre PDF, dupliquer ou supprimer une page. Glissez un PDF (ou une image) sur l'aperçu des pages : ses pages sont ajoutées à l'endroit où vous le lâchez (une ligne violette l'indique). |
| Onglets | Chaque PDF ouvert a son onglet (zoom, position et historique d'annulation séparés). Glisser un PDF sur la page l'ouvre dans un nouvel onglet ; le « + » ou Ctrl+O en ouvre un ou plusieurs. |

Les autres raccourcis : Ctrl+Z / Ctrl+Y (annuler / rétablir), Ctrl+S (enregistrer), Ctrl+N (nouveau document), Ctrl+W (fermer l'onglet), Ctrl+Tab / Ctrl+Maj+Tab (onglet suivant / précédent), Ctrl+molette (zoom) et le clic molette pour vous déplacer dans la page.

Le bouton « Exporter une copie aplatie » fusionne les signatures, les annotations et les champs dans la page. Le document final ne peut alors plus être modifié.

## Mises à jour

Au démarrage, l'application vérifie s'il existe une nouvelle version sur GitHub. Le résultat s'affiche dans le bouton en haut à droite :

- **en rouge** « Mettre à jour : V0.37 → V0.38 » : cliquez, confirmez, et l'application télécharge la nouvelle version, vérifie sa signature et son empreinte, l'installe, puis propose de redémarrer (le bouton devient vert « Redémarrer en V0.38 »). Au redémarrage, une fenêtre explique ce que fait la mise à jour ;
- **en gris** « Version à jour V0.xx » (cliquez pour vérifier de nouveau).

La mise à jour automatique fonctionne à partir de la V0.37. Si `EditeurPDF.exe` est dans un dossier protégé (ex. `C:\Program Files`), l'application propose d'ouvrir la page de téléchargement à la place.

## Sécurité

- **Mises à jour signées.** Chaque version publiée contient un manifeste (`update.json` : version, taille et empreinte SHA-256 de l'exe) signé avec une clé Ed25519 **privée qui ne quitte jamais l'ordinateur du développeur**. L'application ne contient que la clé publique : même quelqu'un qui prendrait le contrôle du compte GitHub ne pourrait pas faire installer un faux programme.
- Avant d'installer, l'application vérifie dans l'ordre : la signature, que la version signée correspond à la version annoncée, la taille, puis l'empreinte SHA-256 du fichier téléchargé. Au moindre problème, rien n'est installé et la version actuelle reste intacte.
- Téléchargement en HTTPS uniquement (certificat vérifié), depuis une adresse fixe ; les redirections hors des domaines de GitHub sont refusées.
- L'application ne contient aucun mot de passe ni jeton, et n'envoie aucune donnée personnelle. Vos PDF ne quittent jamais votre ordinateur.
- Pour vérifier un exe téléchargé manuellement :
  ```powershell
  Get-FileHash .\EditeurPDF.exe -Algorithm SHA256
  ```
- Les dépendances sont figées à des versions précises dans `requirements.txt`.

## Publier une nouvelle version

La clé privée de signature se trouve dans `Documents\EditeurPDF-signature\signing_key.pem`. **Gardez-en une copie de sauvegarde** (clé USB…) et ne la partagez jamais : sans elle, impossible de publier des mises à jour automatiques.

1. Dans `updater.py`, changez `VERSION` (par exemple `0.39` ; gardez deux chiffres après le point : 0.39, 0.40…) et ajoutez en haut de `CHANGELOG` la liste des nouveautés. Elle s'affiche dans la fenêtre « Mise à jour réussie » au premier lancement après la mise à jour.
2. Faites un commit.
3. Lancez `.\publish.ps1 -Version 0.39 -Notes "Nouveautés…"` : il compile, signe, pousse la branche et crée la release GitHub.

## Recompiler

```powershell
python -m venv .venv
.\.venv\Scripts\pip install -r requirements.txt
.\build.ps1
```

## Microsoft Store

La version Store est un paquet MSIX créé par `build_store.ps1`. Installée depuis le Store, l'application ne se connecte jamais à Internet et n'affiche pas de bouton de mise à jour : c'est le Store qui la met à jour. Toutes les étapes de publication et les textes de la fiche sont dans [store/PUBLIER_SUR_LE_STORE.md](store/PUBLIER_SUR_LE_STORE.md).

## Licence

GNU AGPL-3.0 (voir [LICENSE](LICENSE)). Politique de confidentialité : [CONFIDENTIALITE.md](CONFIDENTIALITE.md).

