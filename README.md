<div align="center">

# 📄 Éditeur PDF

**Un lecteur et éditeur de PDF gratuit, open source et 100 % local pour Windows.**

Modifiez le texte, signez, remplissez et créez des formulaires — sans compte, sans abonnement, sans envoyer vos fichiers sur Internet.

[![Télécharger](https://img.shields.io/github/v/release/DjiZoN/EditeurPDF?label=T%C3%A9l%C3%A9charger&style=for-the-badge&color=8b7cff)](https://github.com/DjiZoN/EditeurPDF/releases/latest)
![Windows](https://img.shields.io/badge/Windows-10%20%7C%2011-2b2d3a?style=for-the-badge&logo=windows)
![Python](https://img.shields.io/badge/Python-3.10-2b2d3a?style=for-the-badge&logo=python)

<img src="docs/editeur.png" alt="Éditeur PDF : formulaire rempli et signé" width="900">

</div>

---

## ✨ Pourquoi Éditeur PDF ?

- 🔒 **Vos fichiers restent chez vous** : tout se passe sur votre ordinateur. Seule la vérification des mises à jour contacte GitHub.
- 💸 **Gratuit et open source** : pas de filigrane, pas de compte, pas de publicité.
- 🌙 **Une interface sombre et claire**, avec un bouton pour chaque outil.
- 📦 **Un seul fichier** : `EditeurPDF.exe`, rien à installer.

## 🧰 Fonctionnalités

| | |
|---|---|
| ✏️ **Texte** | Modifier le texte existant du PDF, ajouter du texte en tapant directement sur la page, insérer la date du jour |
| ✍️ **Signature** | Dessiner, taper ou importer sa signature, et l'enregistrer pour la réutiliser |
| ☑️ **Formulaires** | Remplir les formulaires existants et en créer : champs texte, cases à cocher, choix unique, listes déroulantes |
| 🖍️ **Annotations** | Surligner, souligner, barrer, notes, crayon, crochet ✓ et croix ✗ |
| 🔷 **Formes** | Rectangles, ellipses, lignes, flèches, zones de masquage |
| 🗂️ **Onglets** | Plusieurs PDF ouverts en même temps, chacun avec son zoom et son historique |
| 📑 **Pages** | Pivoter, réordonner, insérer, dupliquer et supprimer des pages ; glisser un PDF sur l'aperçu pour ajouter ses pages |
| ↔️ **Édition directe** | Déplacer et redimensionner tout objet à la souris, annuler / rétablir |
| 🔄 **Mise à jour en un clic** | Téléchargement, vérification de la signature et installation depuis l'application |

## 📸 Aperçu

<table>
<tr>
<td width="50%"><img src="docs/texte.png" alt="Ajout de texte directement sur la page"><br><sub><b>Écrire directement sur la page</b> — la police, la taille et la couleur s'appliquent en direct.</sub></td>
<td width="50%"><img src="docs/signature.png" alt="Création de signature"><br><sub><b>Signer</b> — dessinée, tapée ou importée, et enregistrée pour la prochaine fois.</sub></td>
</tr>
<tr>
<td width="50%"><img src="docs/bienvenue.png" alt="Message de bienvenue"><br><sub><b>Premier lancement</b> — un court message de bienvenue.</sub></td>
<td width="50%"><img src="docs/maj.png" alt="Bouton de mise à jour"><br><sub><b>Mises à jour</b> — le bouton devient rouge quand une nouvelle version existe : un clic suffit.</sub></td>
</tr>
</table>

## 🚀 Installation

1. Ouvrez la page **[Dernière version](https://github.com/DjiZoN/EditeurPDF/releases/latest)**.
2. Dans **Assets**, téléchargez `EditeurPDF.exe` et placez-le où vous voulez (par exemple dans `Documents`).
3. Double-cliquez dessus. Si Windows SmartScreen s'affiche, cliquez sur **Informations complémentaires**, puis **Exécuter quand même** (le programme n'est pas signé avec un certificat payant).

> 💡 Pour ouvrir vos PDF directement avec l'éditeur : clic droit sur un PDF → **Ouvrir avec** → **Choisir une autre application** → `EditeurPDF.exe`.

## 🛡️ Sécurité

- Les mises à jour sont **signées** (Ed25519) avec une clé privée qui ne quitte jamais l'ordinateur du développeur. L'application vérifie la signature, puis l'empreinte SHA-256 du fichier, **avant** d'installer quoi que ce soit. Au moindre doute, rien n'est installé.
- Connexions en HTTPS uniquement, vers des adresses GitHub fixes.
- Aucune télémétrie, aucune donnée personnelle envoyée.
- Chaque release indique l'empreinte SHA-256 de l'exe, que vous pouvez vérifier vous-même :
  ```powershell
  Get-FileHash .\EditeurPDF.exe -Algorithm SHA256
  ```

## 📜 Licence et confidentialité

- Licence : [GNU AGPL-3.0](LICENSE).
- Aucune donnée collectée : voir la [politique de confidentialité](CONFIDENTIALITE.md).

## 🛠️ Compiler depuis le code source

```powershell
git clone https://github.com/DjiZoN/EditeurPDF.git
cd EditeurPDF
python -m venv .venv
.\.venv\Scripts\pip install -r requirements.txt
.\.venv\Scripts\python main.py   # lancer sans compiler
.\build.ps1                      # créer dist\EditeurPDF.exe
```

Construit avec [PySide6](https://doc.qt.io/qtforpython-6/) (Qt), [PyMuPDF](https://pymupdf.readthedocs.io/) et [QtAwesome](https://github.com/spyder-ide/qtawesome).
Guide détaillé : [LISEZMOI.md](LISEZMOI.md).
