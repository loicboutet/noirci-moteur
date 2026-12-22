# -*- coding: utf-8 -*-
"""Banc de parite : Python (reference), Ruby et Rust sur les memes documents.

Compare les spans un a un (positions en points de code et type) et mesure
fuite et sur-masquage de chacun avec bench/harness/score.py.

    python engine/parite/parite.py --noirci CHEMIN/noirci \
        [--parts 2] [--fils 1] [--sans-modele] [--moteurs python,ruby,rust] \
        [--sortie DOSSIER] [--jeux real_v0,realvals,wikiner,longs]

Le Python qui lance ce script doit avoir numpy, onnxruntime et tokenizers ;
`ruby` doit trouver les gems onnxruntime et tokenizers (GEM_PATH).
"""
import argparse
import json
import os
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ICI = Path(__file__).resolve().parent
RACINE = ICI.parents[1]
sys.path.insert(0, str(RACINE))

from bench.harness.score import load_jsonl, score  # noqa: E402
from engine.parite.reference import dossier_modele  # noqa: E402


def _longs(docs, par=25, combien=12):
    """Documents bout a bout : les segments du banc sont courts et ne
    traversent jamais les fenetres du modele."""
    longs = []
    for n in range(combien):
        groupe = docs[n * par:(n + 1) * par]
        texte, entites = "", []
        for d in groupe:
            base = len(texte)
            entites += [{**e, "start": e["start"] + base, "end": e["end"] + base}
                        for e in d.get("entities", [])]
            texte += d["text"] + "\n\n"
        longs.append({"id": f"long-{n:02d}", "text": texte, "entities": entites})
    return longs


def jeux():
    def lire(nom, n=None):
        return list(load_jsonl(RACINE / "data" / nom).values())[:n]

    realvals = lire("bench_realvals.jsonl")
    return {
        "real_v0": lire("bench_real_v0.jsonl"),
        "realvals": realvals[:300],
        "wikiner": lire("bench_wikiner.jsonl", 200),
        "longs": _longs(realvals[300:]),
    }


def commande(moteur, args):
    options = ["--sans-modele"] if args.sans_modele else []
    if moteur == "python":
        return [sys.executable, "-B", str(ICI / "reference.py"), *options]
    if moteur == "ruby":
        return ["ruby", str(ICI / "detecter.rb"), *options]
    return [str(args.noirci), "serve", *options]


def lancer(moteur, docs, args):
    """{id: {"id", "entities"}} en repartissant les documents sur des
    processus paralleles."""
    env = dict(os.environ, NOIRCI_FILS=str(args.fils),
               OMP_NUM_THREADS=str(args.fils))
    env.setdefault("NOIRCI_MODELE", str(dossier_modele()))

    def part(k):
        lot = docs[k::args.parts]
        if moteur == "rust":
            entree = [{"action": "detect", "texte": d["text"]} for d in lot]
        else:
            entree = [{"id": d["id"], "text": d["text"]} for d in lot]
        res = subprocess.run(
            commande(moteur, args), env=env, check=True, capture_output=True,
            input="".join(json.dumps(e, ensure_ascii=False) + "\n" for e in entree),
            encoding="utf-8")
        lignes = [json.loads(l) for l in res.stdout.split("\n") if l]
        assert len(lignes) == len(lot), f"{moteur} : {len(lignes)}/{len(lot)}"
        if moteur == "rust":
            for r in lignes:
                assert "erreur" not in r, r["erreur"]
                assert r["modele"] != args.sans_modele, "modele non charge"
            return {d["id"]: {"id": d["id"], "entities": [
                {"start": s["debut"], "end": s["fin"], "type": s["type"],
                 "value": s["valeur"]} for s in r["entites"]]}
                for d, r in zip(lot, lignes)}
        return {r["id"]: r for r in lignes}

    with ThreadPoolExecutor(args.parts) as pool:
        preds = {}
        for p in pool.map(part, range(args.parts)):
            preds.update(p)
    return preds


def cles(pred):
    return [(s["start"], s["end"], s["type"]) for s in pred["entities"]]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--noirci", type=Path,
                    default=RACINE / "cli" / "target" / "release" / "noirci")
    # sobre par defaut : deux processus d'un fil, la machine est partagee
    ap.add_argument("--parts", type=int, default=2)
    ap.add_argument("--fils", type=int, default=1)
    ap.add_argument("--sans-modele", action="store_true")
    ap.add_argument("--moteurs", default="python,ruby,rust")
    ap.add_argument("--jeux", default="real_v0,realvals,wikiner,longs")
    ap.add_argument("--sortie", type=Path)
    args = ap.parse_args()

    moteurs = args.moteurs.split(",")
    tous = jeux()
    echec = False
    lignes, divergences = [], []
    for nom in args.jeux.split(","):
        docs = tous[nom]
        gold = {d["id"]: d for d in docs}
        preds, durees = {}, {}
        for m in moteurs:
            depart = time.time()
            preds[m] = lancer(m, docs, args)
            durees[m] = time.time() - depart
            if args.sortie:
                args.sortie.mkdir(parents=True, exist_ok=True)
                with open(args.sortie / f"{nom}.{m}.jsonl", "w", encoding="utf-8") as f:
                    for p in preds[m].values():
                        f.write(json.dumps(p, ensure_ascii=False) + "\n")
        for m in moteurs:
            r = score(gold, preds[m])["global"]
            identiques = sum(cles(preds[m][i]) == cles(preds[moteurs[0]][i]) for i in gold)
            spans = sum(len(cles(p)) for p in preds[m].values())
            lignes.append((m, nom, len(docs), f"{identiques}/{len(docs)}", spans,
                           f"{r['leak_rate']:.2%}", f"{r['overmask_rate']:.2%}",
                           f"{durees[m]:.0f} s"))
            if identiques != len(docs):
                echec = True
                for i in gold:
                    a, b = set(cles(preds[moteurs[0]][i])), set(cles(preds[m][i]))
                    if a != b:
                        t = gold[i]["text"]
                        divergences.append(
                            f"{m} {nom} {i} : reference seule "
                            f"{[(t[s:e], ty) for s, e, ty in sorted(a - b)]} ; {m} seul "
                            f"{[(t[s:e], ty) for s, e, ty in sorted(b - a)]}")

    entete = ("moteur", "jeu", "docs", "identiques", "spans", "fuite",
              "sur-masquage", "duree")
    for l in (entete, *lignes):
        print("{:<8}{:<10}{:>5}{:>12}{:>7}{:>9}{:>14}{:>8}".format(*l))
    for d in divergences[:60]:
        print(d)
    print(f"{len(divergences)} document(s) divergent(s)")
    sys.exit(1 if echec else 0)


if __name__ == "__main__":
    main()
