"""Recalage de la FORME DE SURFACE des societes sur la realite observee.

Diagnostic du 31/07/2026. On comparait la casse des COMPANY du corpus
d'entrainement a celle des 407 documents reels annotes :

    forme                 corpus v12    reel
    TOUT MAJUSCULE           65,0 %    17,4 %
    multi-mots mixte         27,5 %    17,7 %
    Capitalise mono-mot       6,0 %    40,4 %
    mono-mot autre            1,1 %    16,2 %
    CamelCase                 0,4 %     8,3 %

La distribution est a l'envers. Les pools viennent de BODACC et SIRENE, qui
stockent les raisons sociales en capitales ; personne n'ecrit « PENNYLANE »
dans un email, on ecrit « Pennylane ». Le modele apprenait donc que « une
societe, c'est un mot en capitales », d'ou les 40 % de fuite sur les
editeurs cites par leur marque (Sage, Postmark, GoCardless).

Ce module reecrit la surface des COMPANY selon la distribution reelle, en
recalculant les offsets. Il ne change ni la prose, ni les autres types, ni
le nombre d'entites : seulement la casse et la troncature du nom.

Usage :
    python -m bench.corpus.recasse --in data/corpus_train_v12.jsonl \
        --out data/corpus_train_v14.jsonl
"""

import argparse
import json
import random
import re
import unicodedata

# distribution cible, mesuree sur data/private/reels_train.jsonl
CIBLE = [
    ("capitalise", 0.40),
    ("multi", 0.18),
    ("majuscule", 0.17),
    ("autre", 0.17),
    ("camel", 0.08),
]

_PARASITES = {"SARL", "SAS", "SASU", "EURL", "SA", "SCI", "SNC", "SELARL",
              "GIE", "EI", "SOCIETE", "GROUPE", "ETABLISSEMENTS", "ETS",
              "ASSOCIATION", "LE", "LA", "LES", "DE", "DU", "DES", "ET"}


def _mots(valeur: str) -> list[str]:
    mots = [m for m in re.split(r"[\s]+", valeur.strip()) if m]
    utiles = [m for m in mots if m.upper().strip(".") not in _PARASITES]
    return utiles or mots


def _titre(mot: str) -> str:
    return mot[:1].upper() + mot[1:].lower() if mot else mot


def _sans_accents(s: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", s)
                   if unicodedata.category(c) != "Mn")


def surface(valeur: str, forme: str, rng: random.Random) -> str:
    mots = _mots(valeur)
    if not mots:
        return valeur

    if forme == "majuscule":
        return valeur

    if forme == "multi":
        return " ".join(_titre(m) for m in mots)

    if forme == "capitalise":
        return _titre(mots[0])

    if forme == "camel":
        if len(mots) >= 2:
            return _titre(mots[0]) + _titre(mots[1])
        prefixe = rng.choice(["Go", "My", "Get", "Open", "Easy", "Net"])
        base = _titre(mots[0])
        return prefixe + base if not base.startswith(prefixe) else base + "ly"

    # « autre » : sigle, nom accole a un domaine, ou nom suffixe d'un chiffre.
    # C'est la forme des marques logicielles (n8n, 5000.dev, EBP).
    choix = rng.random()
    base = _sans_accents(mots[0])
    if choix < 0.35 and len(mots) >= 2:
        return "".join(m[0].upper() for m in mots[:4])
    if choix < 0.70:
        tld = rng.choice(["fr", "com", "io", "dev", "app"])
        return f"{base.lower()}.{tld}"
    return _titre(base) + str(rng.randint(2, 365))


def recasse_doc(doc: dict, rng: random.Random) -> dict:
    cibles = [f for f, _ in CIBLE]
    poids = [p for _, p in CIBLE]
    ents = sorted(doc["entities"], key=lambda e: e["start"])

    morceaux, nouvelles, pos, decalage = [], [], 0, 0
    for e in ents:
        if e["start"] < pos:  # chevauchement : on ne touche pas
            continue
        val = e["value"]
        if e["type"] == "COMPANY" and len(val.strip()) >= 3:
            forme = rng.choices(cibles, weights=poids, k=1)[0]
            val = surface(e["value"], forme, rng) or e["value"]
        morceaux.append(doc["text"][pos:e["start"]])
        debut = e["start"] + decalage
        morceaux.append(val)
        nouvelles.append({"start": debut, "end": debut + len(val),
                          "type": e["type"], "value": val})
        decalage += len(val) - (e["end"] - e["start"])
        pos = e["end"]
    morceaux.append(doc["text"][pos:])

    texte = "".join(morceaux)
    for e in nouvelles:
        assert texte[e["start"]:e["end"]] == e["value"], (e, texte[:80])
    return {**doc, "text": texte, "entities": nouvelles}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--in", dest="src", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--seed", type=int, default=14)
    ap.add_argument("--garder", default="prose-reelle",
                    help="domaines laisses intacts, separes par des virgules")
    args = ap.parse_args()

    intacts = {d for d in args.garder.split(",") if d}
    rng = random.Random(args.seed)
    n, touches = 0, 0
    with open(args.src, encoding="utf-8") as src, \
            open(args.out, "w", encoding="utf-8") as out:
        for ligne in src:
            doc = json.loads(ligne)
            n += 1
            if doc.get("domain") not in intacts and doc.get("entities"):
                avant = doc["text"]
                doc = recasse_doc(doc, rng)
                touches += doc["text"] != avant
            out.write(json.dumps(doc, ensure_ascii=False) + "\n")
    print(f"{n} documents, {touches} recasses -> {args.out}")


if __name__ == "__main__":
    main()
