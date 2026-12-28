# Fiche Chrome Web Store (et Edge, Firefox)

## Nom

Noirci : masquer vos données avant l'IA

## Résumé (132 caractères au plus)

Retire noms, sociétés, coordonnées et identifiants de vos textes avant de les envoyer à une IA. Tout se passe sur votre machine.

## Description

Vous collez un mail, un contrat ou un compte rendu dans ChatGPT, Claude, Gemini, Mistral ou Perplexity. Noirci repère ce qui identifie quelqu'un et vous le signale sous le champ de saisie.

Si vous cliquez sur « Masquer », les données sont remplacées par des jetons (PERSON_1, COMPANY_1, IBAN_1). L'IA travaille sur ce texte, et dans sa réponse Noirci remet les vraies valeurs, sur votre écran.

Rien n'est masqué sans votre accord : vous voyez toujours ce que vous envoyez.

Ce qui est repéré : noms de personnes et de sociétés, adresses, communes, adresses électroniques, téléphones, IBAN, SIRET, SIREN, TVA, numéros de sécurité sociale, cartes bancaires, clés d'API, dates de naissance, adresses web. Les autres dates et les montants restent lisibles par défaut, parce que l'IA en a souvent besoin : une case permet de les masquer aussi.

La reconnaissance des noms utilise un modèle français qui tourne dans votre navigateur. Vous le téléchargez une fois (188 Mo), à votre demande, et il sert ensuite hors connexion. Sans lui, coordonnées et identifiants sont quand même repérés, mais pas les noms : l'extension vous le dit.

Aucun détecteur n'est parfait. Relisez votre texte avant de l'envoyer, surtout s'il est sensible.

Vous pouvez ajouter vos propres mots à masquer (votre société, vos clients, vos projets) et essayer le masquage directement dans la fenêtre de l'extension.

Logiciel libre (licence MIT), développé par 5000.dev. Code : https://github.com/loicboutet/noirci-moteur

Catégorie : Outils (confidentialité). Langue : français.

## Objet unique

Pseudonymiser, sur la machine de l'utilisateur, les textes destinés à un service d'IA, et restaurer les valeurs dans les réponses.

## Justification des permissions

| Permission | Pourquoi |
|---|---|
| `storage` | Garder la table jeton / valeur (pour restaurer les réponses) la liste des mots de l'utilisateur et son réglage pour les dates et les montants, sur sa machine. |
| `unlimitedStorage` | Conserver le modèle de 188 Mo en cache sans que le navigateur l'efface quand le disque se remplit. |
| `contextMenus` | Entrée « Copier la sélection sans ses données personnelles » sur les sites de discussion pris en charge. |
| `clipboardWrite` | Écrire ce texte masqué dans le presse-papiers, et le copier quand un champ de saisie refuse d'être modifié. |
| `offscreen` | Faire tourner le modèle dans un document invisible, hors des pages visitées (Chrome et Edge). |
| `https://noirci.fr/telechargements/*` | Télécharger le fichier du modèle, à la demande de l'utilisateur. Aucune autre requête n'est faite. |
| Script sur `chatgpt.com`, `chat.openai.com`, `claude.ai`, `gemini.google.com`, `chat.mistral.ai`, `www.perplexity.ai` | Lire le champ de saisie pour signaler les données personnelles, le remplacer si l'utilisateur le demande, et restaurer les valeurs dans les réponses affichées. |
| `'wasm-unsafe-eval'` | Exécuter le moteur d'inférence WebAssembly embarqué dans l'extension. |

Code distant : **aucun**. Les fichiers JavaScript et WebAssembly (onnxruntime-web) sont dans le paquet. Seul le modèle (poids, vocabulaire, étiquettes : des données, pas du code) est téléchargé, et son empreinte SHA-256 est vérifiée avant usage.

## Confidentialité

Déclaration du formulaire : **aucune donnée utilisateur collectée**, rien de vendu ni transmis à un tiers.

Texte de la politique de confidentialité :

> L'extension Noirci analyse vos textes dans votre navigateur. Aucun texte, aucune donnée détectée et aucune statistique d'usage ne nous est envoyé, ni à personne d'autre. Il n'y a ni compte ni mesure d'audience.
>
> La seule connexion faite par l'extension est le téléchargement du modèle depuis noirci.fr, quand vous le demandez. Notre serveur reçoit alors, comme pour tout téléchargement, votre adresse IP et les informations de votre navigateur, et aucun texte.
>
> La table qui relie les jetons aux vraies valeurs et vos mots à masquer sont enregistrés dans le stockage local de l'extension, sur votre machine, sans chiffrement. Le bouton « Tout oublier » efface la table ; désinstaller l'extension efface tout.
>
> Quand Noirci remet les vraies valeurs dans une réponse, elles sont écrites dans la page affichée : le site de discussion, qui contrôle cette page, peut techniquement les lire.

## À préparer avant le dépôt

- Politique de confidentialité : `https://noirci.fr/confidentialite#extension`.
- Des captures 1280 x 800 (signalement, masquage, réponse restaurée, fenêtre).
- Compte développeur Chrome Web Store, compte Edge, compte addons.mozilla.org.
- Pour Firefox, les fichiers d'onnxruntime sont minifiés : joindre la version utilisée (voir `package.json`) à la demande de relecture.
