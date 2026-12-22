"""Jeux de test que nous n'avons PAS fabriques, convertis au format du harness.

Un detecteur mesure sur les documents de son auteur mesure surtout son auteur.
Ces trois jeux viennent d'ailleurs, sont publics, et aucun de leurs documents
de test n'entre dans notre entrainement :

- mapa    : decisions de justice et comptes rendus medicaux francais, annotes
            par des humains (projet europeen MAPA, CC-BY-4.0). Coupe par
            DOCUMENT entre test et entrainement (bench/corpus/v15.py).
- theodb  : messages courts synthetiques, tranche de test, 500 tires au sort et jamais lus
            (TheoDB/french-pii-eval). Licence des sources non declaree :
            telecharge a la demande, jamais redistribue.
- gretel  : documents financiers synthetiques, tranche de test francaise
            (gretelai/synthetic_pii_finance_multilingual, Apache-2.0). La
            tranche d'entrainement de ce jeu sert a v15 : resultat « dans la
            distribution » pour nous, a lire comme tel.

    pip install datasets huggingface_hub
    python -m bench.real.tiers --sortie data/tiers
    python -m bench.detect.run data/tiers/mapa.jsonl --detector noirci
"""

import argparse
import hashlib
import json
import random
import re
from collections import Counter, defaultdict
from pathlib import Path

NOM = ("family name", "given name", "initial name")
MAPA = {"ORGANISATION": "ORG", "street": "ADDRESS", "postcode": "ADDRESS",
        "city": "CITY", "City": "CITY", "DATE": "DATE"}
MORCEAU = 1800


def _webanno(chemin):
    """Texte reconstruit et spans d'un fichier WebAnno TSV 3.3."""
    jetons = []
    for ligne in Path(chemin).read_text(encoding="utf-8").split("\n"):
        m = re.match(r"^\d+-\d+\t(\d+)-(\d+)\t([^\t]*)\t([^\t]*)\t([^\t]*)", ligne)
        if m:
            jetons.append((int(m[1]), int(m[2]), m[3], m[5]))
    if not jetons:
        return "", []
    buf, prec = [" "] * (jetons[-1][1] + 1), 0
    for a, b, t, _ in jetons:
        for i in range(prec, a - 1):
            buf[i] = "\n"
        t = t.replace("\\", "") if len(t) != b - a else t
        for i, c in enumerate(t[:b - a]):
            buf[a + i] = c
        prec = b
    spans = {}
    for a, b, _, v in jetons:
        for lab in v.split("|"):
            m = re.match(r"(.+?)(?:\[(\d+)\])?$", lab)
            if not m or lab == "_":
                continue
            s = spans.setdefault((m[1].replace("\\", ""), m[2] or f"u{a}"), [a, b])
            s[0], s[1] = min(s[0], a), max(s[1], b)
    return "".join(buf), [(lab, a, b) for (lab, _), (a, b) in spans.items()]


def mapa():
    """-> (test, entrainement). Seul ce qui identifie est garde : « patient »
    ou « avocat general » sont des roles, pas des noms."""
    from huggingface_hub import snapshot_download

    racine = Path(snapshot_download("FrancophonIA/MAPA_Anonymization_package", repo_type="dataset",
                                    allow_patterns=["data/ANNOTATED_DATA/*"])) / "data" / "ANNOTATED_DATA"
    par_domaine = defaultdict(list)
    for f in sorted(racine.rglob("*.tsv")):
        texte, spans = _webanno(f)
        if texte:
            par_domaine[f.relative_to(racine).parts[0]].append((f.name, texte, spans))
    test, train = [], []
    for dom, docs in par_domaine.items():
        docs.sort(key=lambda d: hashlib.md5(d[0].encode()).hexdigest())
        for i, (nom, t, sp) in enumerate(docs):
            dest = train if (dom == "EUR_LEX" or (dom == "MEDICAL" and i % 2)
                             or (dom == "LEGAL" and i % 3 == 2)) else test
            noms = []
            for a, b in sorted((a, b) for lab, a, b in sp if lab.startswith(NOM)):
                if noms and a - noms[-1][1] <= 2 and "\n" not in t[noms[-1][1]:a]:
                    noms[-1][1] = max(b, noms[-1][1])
                else:
                    noms.append([a, b])
            e = [(a, b, "PERSON") for a, b in noms if b - a > 1]
            e += [(a, b, MAPA[lab]) for lab, a, b in sp if lab in MAPA]
            e = [x for x in e if x[1] - x[0] < 120 and "\n" not in t[x[0]:x[1]]]
            deb = k = 0
            while deb < len(t):
                fin = min(deb + MORCEAU, len(t))
                if fin < len(t):
                    n = t.rfind("\n", deb + 600, fin)
                    n = n if n > 0 else t.rfind(". ", deb + 600, fin) + 1
                    fin = n if n > deb else fin
                    for a, b, _ in e:
                        if a < fin < b:
                            fin = a
                if t[deb:fin].strip():
                    dest.append({"id": f"m{dom[0]}{i}-{k}", "domain": dom, "text": t[deb:fin], "entities": [
                        {"start": a - deb, "end": b - deb, "type": y, "value": t[a:b]}
                        for a, b, y in sorted(e) if a >= deb and b <= fin]})
                deb, k = fin, k + 1
    return test, train


def theodb(n=500, graine=1, debut=500):
    """Les documents 500 a 999 du tirage. Les 500 premiers ont servi a trouver
    des defauts de v15 : ils ne peuvent plus la juger."""
    from datasets import load_dataset
    docs = []
    for i, r in enumerate(load_dataset("TheoDB/french-pii-eval", split="test")):
        if r["info"]["language"] == "fr":
            t = r["text"]
            docs.append({"id": f"t{i}", "text": t, "entities": [
                {"start": a, "end": b, "type": k.split(":")[0], "value": t[a:b]}
                for k, v in r["spans"].items() for a, b in v]})
    random.Random(graine).shuffle(docs)
    return docs[debut:debut + n]


def gretel():
    """Les documents dont une annotation est decalee (en plein mot) sont ecartes."""
    from datasets import load_dataset
    docs = []
    mot = str.isalnum
    for r in load_dataset("gretelai/synthetic_pii_finance_multilingual", split="test"):
        if r["language"] != "France":
            continue
        t, sp = r["generated_text"], r["pii_spans"]
        sp = [s for s in (json.loads(sp) if isinstance(sp, str) else sp) if s["end"] <= len(t)]
        if any((s["start"] > 0 and mot(t[s["start"] - 1]) and mot(t[s["start"]]))
               or (s["end"] < len(t) and mot(t[s["end"] - 1]) and mot(t[s["end"]])) for s in sp):
            continue
        e = [{"start": s["start"], "end": s["end"], "type": s["label"], "value": t[s["start"]:s["end"]]}
             for s in sp if s["label"] != "time"]
        if e:
            docs.append({"id": f"g{r['index']}", "text": t, "entities": e})
    return docs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sortie", default="data/tiers")
    a = ap.parse_args()
    sortie = Path(a.sortie)
    sortie.mkdir(parents=True, exist_ok=True)
    test, train = mapa()
    for nom, docs in (("mapa", test), ("mapa_train", train), ("theodb", theodb()), ("gretel", gretel())):
        with open(sortie / f"{nom}.jsonl", "w", encoding="utf-8") as f:
            for d in docs:
                f.write(json.dumps(d, ensure_ascii=False) + "\n")
        print(nom, len(docs), "documents", dict(Counter(e["type"] for d in docs for e in d["entities"])))


if __name__ == "__main__":
    main()
