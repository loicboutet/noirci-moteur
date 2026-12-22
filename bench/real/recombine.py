"""Recombinaison de prose reelle : multiplier les CONTEXTES, pas les copies.

Sur-echantillonner les memes 162 documents fait sur-apprendre leurs phrases.
Ici on decoupe la prose reelle en phrases annotees, puis on recompose des
documents inedits en piochant des phrases de sources differentes.

Ce que ca apporte : une meme societe apparait dans des voisinages varies,
en debut, milieu et fin de document, entouree de phrases qui ne viennent
pas du meme email. Le modele apprend le CONTEXTE LOCAL d'une mention de
societe plutot que la structure d'un document particulier.

Les valeurs sont deja substituees en amont (bench/real/substitute.py) :
aucune donnee client ici.

Usage :
    python -m bench.real.recombine --in data/private/prose_reelle.jsonl \
        --out data/private/prose_recombinee.jsonl --n 6000
"""

import argparse
import json
import random
import re

_SENT = re.compile(r"[^\n]+(?:\n|$)")


def split_sentences(doc: dict) -> list[dict]:
    """Decoupe en lignes/phrases, chacune avec ses entites reindexees."""
    out = []
    for m in _SENT.finditer(doc["text"]):
        s, e = m.start(), m.end()
        chunk = doc["text"][s:e]
        if len(chunk.strip()) < 15:
            continue
        ents = [{"start": x["start"] - s, "end": x["end"] - s,
                 "type": x["type"], "value": x["value"]}
                for x in doc["entities"] if x["start"] >= s and x["end"] <= e]
        out.append({"text": chunk, "entities": ents,
                    "has_company": any(x["type"] == "COMPANY" for x in ents)})
    return out


def compose(pool: list[dict], rng: random.Random, n_lines: int) -> dict:
    """Assemble un document inedit a partir de phrases de sources variees.
    Au moins une phrase sur trois porte une societe."""
    with_co = [p for p in pool if p["has_company"]]
    picks = []
    for i in range(n_lines):
        src = with_co if (i % 3 == 0 and with_co) else pool
        picks.append(rng.choice(src))

    text_parts, ents, pos = [], [], 0
    for p in picks:
        text_parts.append(p["text"])
        for x in p["entities"]:
            ents.append({"start": pos + x["start"], "end": pos + x["end"],
                         "type": x["type"], "value": x["value"]})
        pos += len(p["text"])
    text = "".join(text_parts)
    ents = [e for e in ents if text[e["start"]:e["end"]] == e["value"]]
    return {"text": text, "entities": ents}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--in", dest="src", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--n", type=int, default=6000)
    ap.add_argument("--seed", type=int, default=9)
    args = ap.parse_args()

    docs = [json.loads(l) for l in open(args.src, encoding="utf-8")]
    pool = [s for d in docs for s in split_sentences(d)]
    rng = random.Random(args.seed)
    n_co = sum(1 for p in pool if p["has_company"])
    print(f"{len(pool)} phrases annotees dont {n_co} avec societe")

    with open(args.out, "w", encoding="utf-8") as f:
        for i in range(args.n):
            doc = compose(pool, rng, rng.randint(3, 14))
            if not doc["entities"]:
                continue
            row = {"id": f"recomb-{i:05d}", "domain": "prose-recombinee",
                   "noise": False, **doc}
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    print(f"-> {args.out}")


if __name__ == "__main__":
    main()
