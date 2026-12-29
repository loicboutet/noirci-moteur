---
language: fr
license: mit
library_name: onnx
pipeline_tag: token-classification
tags:
  - token-classification
  - pii
  - anonymization
  - french
  - camembert
base_model: almanach/camembert-base
datasets:
  - DataikuNLP/kiji-pii-training-data
  - gretelai/synthetic_pii_finance_multilingual
  - FrancophonIA/MAPA_Anonymization_package
  - danrun/WikiNER-fr-gold
  - HuggingFaceFW/fineweb-2
---

# Noirci v16 : détection de données personnelles en français

Modèle de reconnaissance d'entités pour **pseudonymiser des documents
français** avant de les envoyer à un LLM. ONNX int8, 186 Mo, sur processeur.

Développé par [5000.dev](https://5000.dev). Essai en ligne :
[noirci.fr](https://noirci.fr). Moteur complet, ligne de commande et extension :
[github.com/loicboutet/noirci-moteur](https://github.com/loicboutet/noirci-moteur).

## La métrique

Une donnée n'est protégée que si **100 % de ses caractères significatifs sont
masqués**. Masquer « Jean » dans « Jean Dupont » compte comme une fuite.

## Résultats, pipeline complet

| Jeu | Données | Fuite | Dont personnes | Masqué en trop |
|---|---|---|---|---|
| Décisions de justice et comptes rendus médicaux | 1 826 | **1,8 %** | 0,6 % | 20,9 % |
| Messages courts, formats du monde entier | 1 230 | **6,4 %** | 1,3 % | 40,0 % |
| Documents financiers | 2 058 | **10,0 %** | 14,8 % | 41,3 % |
| Annonces légales et documents d'entreprise | 657 | **0,0 %** | 0,0 % | 4,5 % |
| Phrases de Wikipédia | 2 362 | **3,2 %** | 0,6 % | 17,6 % |
| Pages professionnelles du web | 619 | **7,9 %** | 1,1 % | 26,5 % |

- **Décisions de justice et comptes rendus médicaux** : 355 extraits de vrais documents français (noms fictifs réinsérés), annotés par des humains dans le projet européen MAPA. D'autres documents de cette collection ont servi à entraîner le modèle (la version 15, entraînée sans eux, laissait passer 2,8 % au lieu de 1,9).
- **Messages courts, formats du monde entier** : 500 messages synthétiques en français du jeu french-pii-eval, écrits par d'autres : mots de passe, comptes, téléphones et adresses étrangers. Le jeu le plus éloigné de nos documents habituels.
- **Documents financiers** : 352 documents synthétiques du jeu Gretel (contrats, relevés, fichiers d'échange). Notre plus mauvais résultat, en partie parce que ce jeu compte comme noms des mots comme « Veuillez » ou « Le Freelance », et comme dates des heures et des durées que Noirci laisse en clair. Sa partie apprentissage a servi à l'entraînement.
- **Annonces légales et documents d'entreprise** : 60 annonces BODACC et 20 documents rédigés à la main, notre propre jeu. Il ressemble à ce que le modèle a appris : à lire comme un contrôle, pas comme une preuve.
- **Phrases de Wikipédia** : 1 700 phrases, hors du monde de l'entreprise. D'autres phrases de la même source ont servi à l'entraînement.
- **Pages professionnelles du web** : 100 vraies pages professionnelles tirées du web, jamais vues par le modèle, annotées par deux IA indépendantes puis arbitrées. Beaucoup parlent de logiciels peu connus : Noirci les masque dans le doute, ce que ce jeu compte comme masqué en trop.

## Résultats, modèle seul

| Modèle | Justice et médical | Messages courts | Financier |
|---|---|---|---|
| **Noirci v16** | 2,0 % | 7,7 % | 9,2 % |
| nym-pii-multilingual | 6,7 % | 6,9 % | 29,7 % |
| bardsai eu-pii v3 | 8,3 % | 8,1 % | 35,3 % |
| GLiNER2 PII | 12,4 % | 13,4 % | 25,6 % |
| Noirci v14 (août 2026) | 15,5 % | 8,0 % | 26,8 % |
| camembert-ner | 39,6 % | 43,5 % | 55,0 % |
| Solstrel EU pro | 40,8 % | 18,1 % | non mesuré |
| Anonym-IA V2 | 48,8 % | 30,4 % | 60,8 % |
| OpenAI privacy-filter | 61,1 % | 24,4 % | 43,6 % |
| tabularis eu-pii-safeguard | 65,9 % | 14,7 % | 65,0 % |
| camembert-pii-fr-v2 | 90,2 % | 1,0 % * | 59,6 % |

- Un pays ou une région seuls n'identifient personne : Noirci les laisse en clair, et nous les retirons de la référence de chaque jeu. La comparaison des modèles seuls garde les jeux d'origine, pays compris.
- « Masqué en trop » est la part du texte masqué que le jeu n'avait pas annotée. Ce n'est pas toujours une erreur : ces jeux ne signalent pas les montants, les références ou certaines dates, que Noirci masque exprès.
- Plusieurs de ces modèles ne cherchent pas les noms d'organisations, ou visent surtout l'anglais. Ils sont pénalisés ici pour ce qu'ils n'ont jamais prétendu faire : la conclusion est « meilleur pour des documents français », pas « meilleur dans l'absolu ».
- Nous avons un avantage sur la première et la troisième colonne : d'autres documents des mêmes collections ont servi à l'entraînement de Noirci. La version 15 entraînée sans ceux de la première y laissait passer 3,1 % au lieu de 2,2. Sur les messages courts, un autre modèle fait mieux que nous.
- \* Ce modèle a été entraîné sur la partie apprentissage du jeu des messages courts, d'où son score. Chaque modèle est lancé avec ses réglages par défaut et un décodage simple ; ses auteurs feraient peut-être mieux.

## Ce qui change depuis la v15

- La v15 masquait trop. Une zone sur laquelle l'ancien modèle et le grand modèle
  n'étaient pas d'accord ne comptait ni juste ni fausse à l'entraînement : elle
  n'a jamais été corrigée sur « prochain », « 14h30 » ou un nombre nu. Ces zones
  ont été relues une à une dans leur texte.
- 9 000 autres pages professionnelles du web et 7 000 textes de travail générés
  (comptes rendus, spécifications, tickets), dont un quart sans aucune donnée.
- Un produit ou un projet propre à un client se masque ; un outil que tout le
  monde utilise reste en clair, comme un pays seul.
- Les poids sont la moyenne de deux entraînements. La prudence passe de 2 à 3.
- Recul connu : adresses étrangères et messages très courts.

## Ce qui changeait déjà avec la v15

- 9 000 paragraphes réels du web français et 3 500 courriers générés, annotés
  par un grand modèle ouvert (Qwen3.6-35B-A3B). Là où nos anciens modèles et
  lui n'étaient pas d'accord, la zone n'a compté ni juste ni fausse.
- Trois jeux tiers libres (Dataiku, Gretel, MAPA) à côté de notre synthétique.
- La prudence est réglée dans le modèle : le score de « rien à masquer » est
  abaissé de 2 (choisi sur des jeux de développement). Il masque donc un peu
  plus que ce que dirait l'argmax d'un entraînement ordinaire.
- Un contrôle à l'export refuse une compression qui ferait fuir.

## Contenu du dépôt

| Fichier | |
|---|---|
| `onnx/model_int8.onnx` | le modèle, compressé en int8, pour processeur |
| `onnx/tokenizer.json`, `onnx/config.json` | le découpage en jetons (sans troncature) et la liste des étiquettes |
| `tokenizer.json`, `tokenizer_config.json`, `config.json` | les mêmes réglages, à l'emplacement habituel |

Les poids en float32 de la v16 ne sont pas publiés. Ceux de la v14 (août 2026)
restent disponibles sous l'étiquette `v14` de ce dépôt.

## Utilisation

Le modèle seul ne suffit pas : dans Noirci, il travaille avec des motifs à sommes
de contrôle, la liste des communes et une passe qui retrouve un nom dans tout le
document. Pour protéger de vrais documents, prenez le
[moteur complet](https://github.com/loicboutet/noirci-moteur). Pour essayer le
modèle nu :

```python
# pip install huggingface_hub onnxruntime "tokenizers<1" numpy
import json
import numpy as np
import onnxruntime as ort
from huggingface_hub import hf_hub_download
from tokenizers import Tokenizer

def fichier(nom):
    return hf_hub_download("5000dev/noirci", f"onnx/{nom}")

decoupe = Tokenizer.from_file(fichier("tokenizer.json"))
noms = json.load(open(fichier("config.json")))["id2label"]
modele = ort.InferenceSession(fichier("model_int8.onnx"))

texte = "Bonjour, je suis Claire Baudry, joignable au 06 12 34 56 78."
jetons = decoupe.encode(texte)  # au-delà de 380 jetons, découpez en fenêtres
ids = np.array([jetons.ids], dtype=np.int64)
scores = modele.run(None, {"input_ids": ids, "attention_mask": np.ones_like(ids)})[0][0]
for (debut, fin), n in zip(jetons.offsets, scores.argmax(-1)):
    if fin > debut and noms[str(n)] != "O":
        print(noms[str(n)], texte[debut:fin])
```

## Étiquettes

PERSON, COMPANY, ADDRESS, CITY, EMAIL, PHONE, DATE, DATE_BIRTH, IBAN, NIR,
SIREN, SIRET, TVA, CARD, PLATE, RG, CADASTRE, IP, IPV6, MAC, AMOUNT, REF, URL,
SECRET, ACCOUNT, AGE, USERAGENT (préfixes B- et I-). Fenêtre conseillée : 380
jetons, recouvrement de 64.

## Limites

- Aucun détecteur n'est infaillible : relisez un document sensible.
- Français d'abord. Des formats étrangers sont couverts, pas les autres langues.
- Il masque trop plutôt que trop peu.
- Le texte masqué reste une donnée personnelle au sens du RGPD tant que la
  table de correspondance existe.

## Licence et attributions

MIT. Encodeur : `almanach/camembert-base` (MIT). Données : MAPA et
WikiNER-fr-gold (CC-BY-4.0), Dataiku et Gretel (Apache-2.0), FineWeb2 (ODC-By),
BODACC et INSEE (Licence Ouverte).
