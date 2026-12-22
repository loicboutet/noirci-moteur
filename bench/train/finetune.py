"""Fine-tune NER PII maison (phase 2, fine-tune si trous — analyse §8).

Base : cmarkea/distilcamembert-base (68M, MIT) — seul format entrainable en
un temps raisonnable sur le CPU 16 coeurs du VPS. Labels : BIO sur les 19
types du benchmark. Train : sous-ensemble du corpus 100k (pool TRAIN).
Eval : bench_v1 (pool EVAL disjoint) via le harness.

Usage :
    python -m bench.train.finetune --n-train 20000 --epochs 2 \
        --out models/pii-distilcamembert-v0

Boucle torch manuelle (pas de Trainer : evite la dependance accelerate).
"""

import argparse
import json
import random
from pathlib import Path

import numpy as np
import torch
from torch.utils.data import DataLoader, Dataset

from bench.pii.generators import TYPES

BASE = "cmarkea/distilcamembert-base"  # defaut, surchargable par --base
MAX_LEN = 384  # v6 : documents longs (bug de troncature 2026-07-29)

LABELS = ["O"] + [f"{p}-{t}" for t in TYPES for p in ("B", "I")]
LABEL2ID = {l: i for i, l in enumerate(LABELS)}


def load_segments(path, limit=None):
    segs = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            segs.append(json.loads(line))
            if limit and len(segs) >= limit:
                break
    return segs


def align_labels(seg, tokenizer):
    enc = tokenizer(seg["text"], truncation=True, max_length=MAX_LEN,
                    return_offsets_mapping=True)
    labels = []
    ents = seg["entities"]
    for (s, e) in enc["offset_mapping"]:
        if s == e:  # tokens speciaux
            labels.append(-100)
            continue
        lab = "O"
        for ent in ents:
            # chevauchement, PAS inclusion stricte : le token sentencepiece
            # '▁Jean' porte l'espace precedent (s = start-1) ; l'inclusion
            # stricte l'etiquetait O et le modele apprenait a ignorer le
            # premier token de chaque entite (bug v0 : 95 % de fuite,
            # toutes partielles)
            if max(s, ent["start"]) < min(e, ent["end"]):
                prefix = "B" if s <= ent["start"] else "I"
                lab = f"{prefix}-{ent['type']}"
                break
        labels.append(LABEL2ID[lab])
    enc.pop("offset_mapping")
    enc["labels"] = labels
    return enc


class NerDataset(Dataset):
    def __init__(self, segments, tokenizer):
        self.items = [align_labels(s, tokenizer) for s in segments]

    def __len__(self):
        return len(self.items)

    def __getitem__(self, i):
        return self.items[i]


def collate(batch, pad_id):
    width = max(len(b["input_ids"]) for b in batch)
    out = {"input_ids": [], "attention_mask": [], "labels": []}
    for b in batch:
        pad = width - len(b["input_ids"])
        out["input_ids"].append(b["input_ids"] + [pad_id] * pad)
        out["attention_mask"].append(b["attention_mask"] + [0] * pad)
        out["labels"].append(b["labels"] + [-100] * pad)
    return {k: torch.tensor(v) for k, v in out.items()}


@torch.no_grad()
def predict_spans(model, tokenizer, text):
    enc = tokenizer(text, truncation=True, max_length=MAX_LEN,
                    return_offsets_mapping=True, return_tensors="pt")
    offsets = enc.pop("offset_mapping")[0].tolist()
    enc = {k: v.to(model.device) for k, v in enc.items()}
    pred = model(**enc).logits[0].argmax(-1).tolist()
    spans, cur = [], None
    for (s, e), p in zip(offsets, pred):
        lab = LABELS[p]
        if s == e or lab == "O":
            cur = None
            continue
        prefix, _, etype = lab.partition("-")
        if cur is not None and cur[2] == etype and prefix == "I":
            cur[1] = e
        else:
            cur = [s, e, etype]
            spans.append(cur)
    return [{"start": s, "end": e, "type": t, "value": text[s:e]}
            for s, e, t in spans]


def evaluate(model, tokenizer, gold_path, pred_out):
    from bench.harness.score import format_report, load_jsonl, score

    model.eval()
    gold = load_jsonl(gold_path)
    preds = {}
    for did, doc in gold.items():
        preds[did] = {"id": did, "entities": predict_spans(model, tokenizer, doc["text"])}
    with open(pred_out, "w", encoding="utf-8") as f:
        for p in preds.values():
            f.write(json.dumps(p, ensure_ascii=False) + "\n")
    report = score(gold, preds)
    print(format_report(report), flush=True)
    return report["global"]["leak_rate"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--train", default="data/corpus_train_100k.jsonl")
    ap.add_argument("--eval", default="data/bench_v1.jsonl")
    ap.add_argument("--n-train", type=int, default=20000)
    ap.add_argument("--epochs", type=int, default=2)
    ap.add_argument("--batch", type=int, default=16)
    ap.add_argument("--lr", type=float, default=5e-5)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--out", default="models/pii-distilcamembert-v0")
    ap.add_argument("--device", default="auto", choices=["auto", "cpu", "cuda"])
    ap.add_argument("--base", default=BASE)
    args = ap.parse_args()

    torch.manual_seed(args.seed)
    random.seed(args.seed)
    device = args.device
    if device == "auto":
        device = "cuda" if torch.cuda.is_available() else "cpu"
    if device == "cpu":
        torch.set_num_threads(14)
    print(f"device: {device}", flush=True)

    from transformers import AutoModelForTokenClassification, AutoTokenizer

    tokenizer = AutoTokenizer.from_pretrained(args.base)
    model = AutoModelForTokenClassification.from_pretrained(
        args.base, num_labels=len(LABELS),
        id2label=dict(enumerate(LABELS)), label2id=LABEL2ID,
    ).to(device)

    segs = load_segments(args.train, args.n_train)
    print(f"train: {len(segs)} segments, labels: {len(LABELS)}", flush=True)
    ds = NerDataset(segs, tokenizer)
    dl = DataLoader(ds, batch_size=args.batch, shuffle=True,
                    collate_fn=lambda b: collate(b, tokenizer.pad_token_id))

    optim = torch.optim.AdamW(model.parameters(), lr=args.lr)
    steps_total = len(dl) * args.epochs
    sched = torch.optim.lr_scheduler.LinearLR(
        optim, start_factor=1.0, end_factor=0.05, total_iters=steps_total)

    model.train()
    step = 0
    for epoch in range(args.epochs):
        for batch in dl:
            batch = {k: v.to(device) for k, v in batch.items()}
            optim.zero_grad()
            loss = model(**batch).loss
            loss.backward()
            optim.step()
            sched.step()
            step += 1
            if step % 50 == 0:
                print(f"epoch {epoch} step {step}/{steps_total} "
                      f"loss {loss.item():.4f}", flush=True)
        out = Path(args.out)
        out.mkdir(parents=True, exist_ok=True)
        model.save_pretrained(out)
        tokenizer.save_pretrained(out)
        print(f"== eval bench_v1 apres epoch {epoch} ==", flush=True)
        leak = evaluate(model, tokenizer, args.eval,
                        f"data/pred_finetune_epoch{epoch}.jsonl")
        print(f"LEAK GLOBAL epoch {epoch}: {leak:.2%}", flush=True)
        model.train()


if __name__ == "__main__":
    main()
