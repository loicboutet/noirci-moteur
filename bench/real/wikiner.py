"""Conversion WikiNER-fr-gold (CC-BY-4.0) vers le format harness.

Corpus Wikipedia FR corrige main (danrun/WikiNER-fr-gold) : PER/LOC/ORG/MISC
en BIOES avec POS. Ce n'est PAS du document metier : il sert de test de
robustesse hors distribution pour la couverture PERSON/CITY/COMPANY.
MISC (evenements, oeuvres) n'est pas du PII : exclu du gold, donc masquer un
MISC comptera en sur-masquage (assume, documente).

Detokenisation : jointure par espaces avec regles FR (apostrophes, ponctuation),
offsets construits pendant l'assemblage.

Usage :
    python -m bench.real.wikiner --n 1500 --out data/bench_wikiner.jsonl
"""

import argparse
import json
import random
from pathlib import Path

SRC = Path("data/external/wikiner-fr-gold.conll")
TYPE_MAP = {"PER": "PERSON", "LOC": "CITY", "ORG": "COMPANY"}

_NO_SPACE_BEFORE = set(".,;:!?)]}»%")
_NO_SPACE_AFTER = set("([{«")


def _sentences():
    sent = []
    for line in SRC.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            if sent:
                yield sent
                sent = []
            continue
        parts = line.split(" ")
        if len(parts) >= 3:
            sent.append((parts[0], parts[-1]))
    if sent:
        yield sent


def to_segment(sent) -> dict:
    text = ""
    spans = []
    cur = None
    for token, label in sent:
        if text and not (token and token[0] in _NO_SPACE_BEFORE) \
                and not (text and text[-1] in _NO_SPACE_AFTER) \
                and not text.endswith("'"):
            text += " "
        start = len(text)
        text += token
        end = len(text)

        prefix, _, raw = label.partition("-")
        etype = TYPE_MAP.get(raw)
        if prefix in ("B", "S") and etype:
            cur = {"start": start, "end": end, "type": etype}
            spans.append(cur)
        elif prefix in ("I", "E") and etype and cur and cur["type"] == etype:
            cur["end"] = end
        else:
            cur = None
    for s in spans:
        s["value"] = text[s["start"]:s["end"]]
    return {"text": text, "entities": spans}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=1500)
    ap.add_argument("--negatives", type=int, default=200)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--out", default="data/bench_wikiner.jsonl")
    args = ap.parse_args()

    with_ent, without = [], []
    for sent in _sentences():
        seg = to_segment(sent)
        if len(seg["text"]) < 40:
            continue
        (with_ent if seg["entities"] else without).append(seg)

    rng = random.Random(args.seed)
    picked = rng.sample(with_ent, min(args.n, len(with_ent))) + \
        rng.sample(without, min(args.negatives, len(without)))
    with open(args.out, "w", encoding="utf-8") as f:
        for i, seg in enumerate(picked):
            row = {"id": f"wikiner-{i:05d}", "domain": "wikiner",
                   "noise": False, **seg}
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    n_ent = sum(len(s["entities"]) for s in picked)
    print(f"{len(picked)} segments, {n_ent} entites -> {args.out}")


if __name__ == "__main__":
    main()
