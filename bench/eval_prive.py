"""Evaluation sur les documents REELS annotes a la main (jeu prive).

C'est la mesure de verite pour la correspondance professionnelle : prose
authentique, annotation exhaustive relue, documents jamais vus a
l'entrainement (split par hash, 11 des 48).

Les donnees restent dans data/private/ (hors git). Ce script n'affiche que
des metriques, jamais de valeur.

Usage :
    python -m bench.eval_prive --detector lite
    python -m bench.eval_prive --detector lite --types COMPANY
"""

import argparse

from bench.harness.score import format_report, load_jsonl, score

GOLD = "data/private/reels_eval.jsonl"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--detector", default="lite")
    ap.add_argument("--gold", default=GOLD)
    ap.add_argument("--types", nargs="*", help="limiter le rapport a ces types")
    args = ap.parse_args()

    from bench.detect.run import DETECTORS

    detector = DETECTORS[args.detector]
    gold = load_jsonl(args.gold)
    preds = {d: {"id": d, "entities": detector(doc["text"])}
             for d, doc in gold.items()}
    report = score(gold, preds)

    if args.types:
        for t in args.types:
            st = report["per_type"].get(t)
            if st:
                print(f"{t:<10} total {st['total']:>4}  fuite {st['leak_rate']:>6.1%}  "
                      f"P {st['exact_precision']:.2f}  R {st['exact_recall']:.2f}")
    else:
        print(format_report(report))
    g = report["global"]
    print(f"\n{args.detector} sur {len(gold)} documents reels : "
          f"fuite {g['leak_rate']:.2%}, sur-masquage {g['overmask_rate']:.1%}")


if __name__ == "__main__":
    main()
