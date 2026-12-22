"""Fidelite aller-retour en batch (analyse §5.1, metrique 6).

Pour N segments du bench : detection hybrid -> pseudonymisation -> tache
LLM reelle (claude CLI) -> restauration -> verification :
  (a) AUCUNE valeur gold ne doit apparaitre dans le prompt envoye au LLM
  (b) jetons deformes par le LLM (inconnus dans la reponse) et jetons
      restaures / non utilises
  (c) plus aucun jeton TYPE_n dans la reponse restauree

Usage :
    python -m bench.roundtrip --gold data/bench_v2.jsonl --n 100 \
        --model haiku --out data/roundtrip_v2.json
"""

import argparse
import json
import random
import re
import subprocess

from bench.detect.run import DETECTORS
from engine.anonymizer import SYSTEM_HINT, Table, pseudonymize, restore
from bench.harness.score import load_jsonl

TASK = ("\n---\nRésume ce document en 2 phrases en citant précisément les "
        "personnes, sociétés, montants et références concernés.")

_TOKEN_RE = re.compile(r"\b[A-Z][A-Z_]*_\d+\b")


def _llm(prompt: str, model: str) -> str:
    r = subprocess.run(["claude", "-p", prompt, "--model", model],
                       capture_output=True, text=True, timeout=180)
    return r.stdout.strip()


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip().lower()


def run_one(doc: dict, model: str) -> dict:
    text = doc["text"]
    spans = DETECTORS["hybrid"](text)
    masked, table = pseudonymize(text, spans)

    # (a) fuite dans le prompt : valeur gold (normalisee) presente en clair ?
    masked_norm = _norm(masked)
    leaked = [e["value"] for e in doc.get("entities", [])
              if len(_norm(e["value"])) >= 4 and _norm(e["value"]) in masked_norm]

    reply = _llm(SYSTEM_HINT + "\n\nDocument :\n" + masked + TASK, model)
    restored, report = restore(reply, table)

    return {
        "id": doc["id"],
        "n_tokens": len(table.tokens),
        "leaked_in_prompt": leaked,
        "reply_empty": not reply,
        "unknown_tokens": report["unknown"],
        "restored": report["restored"],
        "unused": len(report["unused"]),
        "tokens_left_after_restore": _TOKEN_RE.findall(restored),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--gold", default="data/bench_v2.jsonl")
    ap.add_argument("--n", type=int, default=100)
    ap.add_argument("--model", default="haiku")
    ap.add_argument("--seed", type=int, default=5)
    ap.add_argument("--out", default="data/roundtrip_v2.json")
    args = ap.parse_args()

    gold = list(load_jsonl(args.gold).values())
    rng = random.Random(args.seed)
    docs = rng.sample([d for d in gold if d.get("entities")], args.n)

    results = []
    for i, doc in enumerate(docs, 1):
        try:
            results.append(run_one(doc, args.model))
        except Exception as exc:  # un echec LLM ne tue pas le batch
            results.append({"id": doc["id"], "error": str(exc)})
        if i % 10 == 0:
            print(f"{i}/{len(docs)}", flush=True)

    ok = [r for r in results if "error" not in r and not r["reply_empty"]]
    summary = {
        "n": len(results),
        "llm_ok": len(ok),
        "prompts_avec_fuite": sum(1 for r in ok if r["leaked_in_prompt"]),
        "valeurs_fuitees": sorted({v for r in ok for v in r["leaked_in_prompt"]}),
        "reponses_avec_jetons_inconnus": sum(1 for r in ok if r["unknown_tokens"]),
        "jetons_inconnus": sorted({t for r in ok for t in r["unknown_tokens"]}),
        "reponses_avec_jetons_non_restaures": sum(
            1 for r in ok if r["tokens_left_after_restore"]),
        "taux_restauration_moyen": round(
            sum(r["restored"] / max(1, r["restored"] + r["unused"]) for r in ok)
            / max(1, len(ok)), 4),
    }
    json.dump({"summary": summary, "results": results},
              open(args.out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
