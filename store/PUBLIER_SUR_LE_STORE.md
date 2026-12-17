# Publier Éditeur PDF sur le Microsoft Store

Ce guide explique les étapes à faire **vous-même** (compte, identité, envoi) et donne tous les textes à copier dans Partner Center.

## 1. Créer le compte développeur

1. Allez sur <https://storedeveloper.microsoft.com> et choisissez **Particulier** (individual).
2. Connectez-vous avec votre compte Microsoft et suivez la vérification d'identité (pièce d'identité + selfie). Elle peut prendre quelques jours.

## 2. Réserver le nom de l'application

Dans Partner Center : **Applications et jeux → Nouveau produit → Application MSIX ou PWA**, puis entrez le nom.

Le nom doit être unique dans tout le Store. « Éditeur PDF » est probablement déjà pris ; idées de rechange : *Éditeur PDF Libre*, *Atelier PDF*, *DjiZoN PDF*.

## 3. Récupérer l'identité du paquet

Dans le produit : **Gestion des produits → Identité du produit**. Notez :

| Partner Center | Paramètre du script |
|---|---|
| Package/Identity/Name | `-IdentityName` |
| Package/Identity/Publisher (commence par `CN=`) | `-Publisher` |
| Package/Properties/PublisherDisplayName | `-PublisherDisplayName` |
| le nom réservé | `-DisplayName` |

## 4. Créer le paquet

```powershell
.\build_store.ps1 -IdentityName "VALEUR" -Publisher "CN=VALEUR" -PublisherDisplayName "VALEUR" -DisplayName "NOM RÉSERVÉ"
```

Le fichier `store\EditeurPDF-0.40.0.0.msix` est créé. **Pas besoin de le signer** : le Store le signe lui-même.

## 5. Remplir la soumission

### Tarification et disponibilité
- Prix : **Gratuit**. Visibilité : publique (ou « Audience privée » pour tester d'abord).

### Propriétés
- Catégorie : **Productivité** (sous-catégorie possible : aucune).
- Politique de confidentialité : `https://github.com/DjiZoN/EditeurPDF/blob/main/CONFIDENTIALITE.md`
- Site web : `https://github.com/DjiZoN/EditeurPDF`
- Contact de support : `https://github.com/DjiZoN/EditeurPDF/issues`
- Configuration requise : clavier et souris recommandés.

### Classification par âge (questionnaire IARC)
Catégorie « Application » (pas un jeu). Répondez **Non** à tout : pas de violence, pas de contenu sexuel, pas d'échanges entre utilisateurs, pas d'achats, pas de partage de position, pas de collecte de données personnelles. Résultat attendu : tout public.

### Paquets
Déposez le fichier `.msix`.

### Fiche du Store (langue : français (Canada))

**Description :**

> Éditeur PDF est un lecteur et éditeur de fichiers PDF gratuit, open source et sans publicité.
>
> Modifiez le texte existant d'un PDF, ajoutez du texte directement sur la page, signez vos documents, remplissez et créez de vrais formulaires (champs texte, cases à cocher, choix de réponse, listes déroulantes), annotez, surlignez et organisez les pages.
>
> Ouvrez plusieurs PDF en onglets, et glissez un PDF sur l'aperçu des pages pour ajouter ses pages au document ouvert.
>
> Vos fichiers restent sur votre ordinateur : l'application ne se connecte jamais à Internet, ne collecte aucune donnée et ne demande aucun compte.
>
> Le code source est public : github.com/DjiZoN/EditeurPDF

**Caractéristiques du produit** (une par ligne) :
- Modifier le texte existant d'un PDF
- Écrire directement sur la page
- Signer : signature dessinée, tapée ou importée
- Remplir et créer des formulaires PDF
- Surligner, souligner, barrer, notes, formes
- Pivoter, réordonner, insérer et supprimer des pages
- Plusieurs PDF ouverts en onglets
- Fonctionne hors ligne, sans compte ni publicité

**Termes de recherche** (7 maximum) : PDF, éditeur PDF, signer PDF, formulaire PDF, modifier PDF, annoter PDF, lecteur PDF

**Captures d'écran** (au moins 1366 × 768) : `docs/editeur.png`, `docs/texte.png`. Ajoutez une capture avec plusieurs onglets ouverts.

**Mentions légales (Copyright)** : © 2026 DjiZoN — Licence AGPL-3.0

### Notes pour la certification
Copiez ce texte dans « Notes pour la certification » :

> Application de bureau Win32 (Python / Qt) empaquetée en MSIX. La capacité runFullTrust est nécessaire car il s'agit d'une application de bureau classique. L'application ne se connecte pas à Internet dans la version Store (aucune mise à jour intégrée : les mises à jour passent par le Store). Aucun compte n'est nécessaire pour la tester : ouvrez n'importe quel PDF. Code source : https://github.com/DjiZoN/EditeurPDF
>
> Desktop Win32 app (Python / Qt) packaged as MSIX; runFullTrust is required because it is a classic desktop app. No network access in the Store build (no self-update: updates come from the Store). No account needed to test: open any PDF. Source: https://github.com/DjiZoN/EditeurPDF

## 6. Envoyer et attendre

Cliquez **Soumettre à la Store**. La vérification prend généralement de quelques heures à quelques jours. En cas de refus, Partner Center indique la raison : corrigez puis soumettez de nouveau.

## Versions suivantes

1. Changez `VERSION` et `CHANGELOG` dans `updater.py` (comme pour GitHub).
2. Relancez `build_store.ps1` avec les mêmes valeurs.
3. Dans Partner Center : **Mettre à jour** la soumission et déposez le nouveau `.msix`.

Les utilisateurs du Store reçoivent la mise à jour automatiquement.
