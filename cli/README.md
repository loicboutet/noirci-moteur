# noirci, en ligne de commande

Pseudonymisation réversible, en local, sans aucun appel réseau : ce qui part
chez le fournisseur du modèle est masqué, ce qui revient est restauré.

La détection est la même que celle dont le projet publie les mesures
(`noirci`) : motifs et sommes de contrôle, vocabulaire local, modèle de
reconnaissance d'entités, communes et propagation sur tout le document.

## Installer

Les archives de [noirci.fr/telechargements](https://noirci.fr/telechargements) existent pour Linux x86_64 et arm64 (glibc
2.35 ou plus, donc Debian 12 et Ubuntu 22.04), macOS Apple Silicon et Intel,
et Windows x86_64. L'empreinte de chacune est affichée sur la page.

L'archive contient aussi la bibliothèque ONNX Runtime officielle : elle doit
rester **dans le même dossier** que `noirci`.

Le modèle (environ 180 Mo) se télécharge à part, depuis la
même page (« Modèle seul » : `model_int8.onnx`, `tokenizer.json`,
`config.json`). Sous Linux x86_64, le paquet complet le contient déjà. Il est
cherché dans `NOIRCI_MODELE`, puis dans un dossier `modele/` à côté du
binaire, puis dans `~/.local/share/noirci/modele`.

Sans modèle, le binaire fonctionne et le dit : clés, identifiants et
coordonnées restent masqués, **les noms de personnes et de sociétés ne le sont
pas** (sauf ceux de votre vocabulaire).

## Commandes

```bash
noirci mask --table /tmp/t.json < question.txt | mon-agent | \
  noirci unmask --table /tmp/t.json

noirci detect --json < message.txt    # liste sans rien modifier
```

```
$ noirci mask --table t.json < message.txt
Bonjour PERSON_1,
Le devis de AMOUNT_1 pour la COMPANY_1 est validé.
Contact : EMAIL_1, PHONE_1.
```

La table de correspondance porte les vraies valeurs : le fichier est créé
lisible par vous seul (0600 sous Linux et macOS ; sous Windows, ce sont les
droits du dossier qui s'appliquent). Sans `--table`, elle part sur la sortie
d'erreur.

Les positions rendues par `detect` sont comptées en caractères (points de
code), comme dans la version Python.

### Votre vocabulaire

Aucun modèle ne devinera que « 5000 » est une raison sociale. Déclarez vos
noms, clients et projets, un par ligne, et passez le fichier à `mask`,
`detect`, `serve` ou `mcp` :

```
5000.dev = COMPANY
Projet Héron
Ferrand-Lemoine = PERSON
```

```bash
noirci mask --vocabulaire noms.txt < message.txt
```

### Mode résident

`noirci serve` garde le modèle en mémoire : une ligne JSON en entrée, une
ligne JSON en sortie.

```
{"action":"mask","texte":"Bonjour Claire Baudry."}
{"action":"detect","texte":"..."}
{"action":"unmask","texte":"...","jetons":{"PERSON_1":"Claire Baudry"}}
```

`NOIRCI_FILS` règle le nombre de fils d'inférence.

Les réponses de `mask` et `detect` portent `"modele": false` quand les noms
n'ont pas été cherchés.

## Brancher un agent (MCP)

Un outil « anonymise ce texte » arrive trop tard : pour l'appeler, l'agent a
déjà lu le texte en clair, donc l'a déjà envoyé. `noirci mcp` ne prend que des
**chemins de fichier** :

| Outil | Entrée | Ce qui revient dans la conversation |
|---|---|---|
| `anonymiser_fichier` | `chemin`, `dossier` | le texte masqué |
| `restaurer_vers_fichier` | `chemin_jetonise`, `chemin_sortie`, `dossier` | le chemin écrit et un décompte, jamais le contenu |

```bash
claude mcp add noirci -- noirci mcp --racine "$HOME/dossiers-clients"
```

- `--racine DOSSIER` (répétable) : le serveur ne lit et n'écrit que là. Par
  défaut, le dossier courant. Sans cette limite, l'outil deviendrait un moyen
  de lire n'importe quel fichier du poste.
- Les tables sont gardées dans `~/.local/share/noirci/tables` (`--tables` pour
  changer), une par `dossier` : les fichiers d'une même affaire partagent les
  jetons. L'agent ne peut pas les lire par ces outils.
- Sans modèle, le serveur **refuse** d'anonymiser, sauf `--sans-modele`.
- `--vocabulaire FICHIER` est accepté.
- Fichiers texte UTF-8, 2 Mo au plus. Les PDF et documents bureautiques sont à
  convertir avant.
- `chemin_sortie` doit être un fichier qui n'existe pas encore.

### Le mur : interdire la lecture directe

Le serveur MCP est la porte. Sans un mur à côté, l'agent lit le fichier en
clair par un autre chemin. Exemple pour Claude Code. Le script, à enregistrer
dans `~/.claude/hooks/proteger.py` :

```python
#!/usr/bin/env python3
"""Hook PreToolUse : refuse a l'agent l'acces aux dossiers donnes en argument.
En cas de doute ou d'erreur, il refuse."""
import json
import os
import sys
from pathlib import Path


def dans(chemin, dossier):
    return chemin == dossier or dossier in chemin.parents


def refuse(evenement, proteges):
    outil = evenement["tool_name"]
    args = evenement.get("tool_input", {})
    ici = Path(evenement["cwd"]).resolve()

    def reel(p):
        return (ici / os.path.expanduser(p)).resolve()

    if outil == "Bash":
        commande = args.get("command", "")
        return any(dans(ici, d) or d.name in commande for d in proteges)
    if outil in ("Grep", "Glob"):
        base = reel(args.get("path") or ".")
        # une recherche de contenu lancee au-dessus du dossier le traverse
        return any(dans(base, d) or (outil == "Grep" and dans(d, base))
                   for d in proteges)
    chemin = args.get("file_path") or args.get("notebook_path")
    return bool(chemin) and any(dans(reel(chemin), d) for d in proteges)


try:
    proteges = [Path(os.path.expanduser(p)).resolve() for p in sys.argv[1:]]
    bloque = not proteges or refuse(json.load(sys.stdin), proteges)
except Exception:
    bloque = True

if bloque:
    print("Dossier protege : utiliser l'outil MCP noirci anonymiser_fichier "
          "(et restaurer_vers_fichier pour produire un document).",
          file=sys.stderr)
    sys.exit(2)
```

Et dans `~/.claude/settings.json` :

```json
{
  "permissions": {
    "deny": ["Read(~/dossiers-clients/**)"]
  },
  "hooks": {
    "PreToolUse": [
      {
        "matcher": "Read|Edit|Write|NotebookEdit|Grep|Glob|Bash",
        "hooks": [
          {
            "type": "command",
            "command": "python3 ~/.claude/hooks/proteger.py ~/dossiers-clients"
          }
        ]
      }
    ]
  }
}
```

Ce que ce mur ne fait pas : pour `Bash`, il ne regarde que le nom du dossier
dans la commande. Une commande qui le contourne (variable, joker, `grep -r`
depuis un dossier parent) passe. Gardez les dossiers protégés **hors** du
dossier de travail de l'agent, et ajoutez le bac à sable de votre outil si
l'enjeu le demande. Un fichier collé dans la conversation ou mentionné avec
`@` est envoyé tel quel.

## Temps mesurés

Mesurés le 22/12/2026 avec la construction des releases, sur un serveur Linux
x86_64 partagé et chargé (charge de 2 à 22 pendant les mesures), message de
222 caractères. Le temps processeur est le plus fiable des deux.

| | Temps processeur | Temps d'horloge |
|---|---|---|
| `mask --sans-modele` | 0,1 à 0,2 s | 0,4 à 1,2 s |
| `mask` avec modèle, rechargé à chaque fois | 0,8 s | 2,3 à 3 s, davantage sous forte charge |
| `serve`, modèle résident, 1 fil | | environ 200 ms par message |
| `serve`, modèle résident, 4 fils | | environ 110 ms par message |

Le binaire pèse 6,6 Mo, la bibliothèque ONNX Runtime 24 Mo, le modèle environ
180 Mo. Pour un agent qui appelle en boucle, utiliser `serve` ou `mcp`.

## Parité

Les motifs, fenêtres et listes ne sont pas recopiés : ils sont exportés de la
référence Python vers `src/donnees/regles.json`, et les listes (communes,
outils grand public, formes connues) sont copiées dans `src/donnees/` puis
embarquées dans le binaire.

```bash
# apres un changement de la reference ou du modele : regles ET vecteurs
python engine/parite/generer_vecteurs.py

# Python, Ruby et Rust sur les memes documents
python engine/parite/parite.py --noirci cli/target/release/noirci
```

Deux écarts assumés avec Python : la base SIRENE facultative (plus livrée nulle
part) n'est pas portée, et les fichiers en Unicode décomposé (NFD) n'ont pas
été mesurés.

## Construire

Rust 1.85 ou plus.

```bash
cd cli && cargo build --release && cargo test --release
# avec la parite modele :
NOIRCI_MODELE_TEST=../models/<dossier du modele> cargo test --release
```

**Attention** : sans autre réglage, la crate `ort` télécharge et lie en statique
une construction d'ONNX Runtime qui ne rend pas les mêmes étiquettes que la
référence (19 documents différents sur 592) et qui demande glibc 2.38. Pour
obtenir le binaire des releases, lier la bibliothèque officielle :

```bash
export ORT_LIB_PATH=/chemin/onnxruntime-linux-x64-1.28.0/lib
export ORT_PREFER_DYNAMIC_LINK=1
export RUSTFLAGS='-C link-arg=-Wl,-rpath,$ORIGIN'    # @loader_path sur Mac
cargo build --release
cp -L "$ORT_LIB_PATH/libonnxruntime.so.1" target/release/
```
