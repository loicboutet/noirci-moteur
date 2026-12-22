"""Entrainement GPU de la v15, a partir de n'importe quel encodeur.

Difference avec finetune.py : precision bf16, lots tries par longueur, fenetres
chevauchantes pour les documents longs (rien n'est tronque), type IGNORE, et
evaluation a la fin sur les jeux de DEVELOPPEMENT seulement. Les jeux de test
se mesurent a part, une fois, sur le modele choisi.

    python -m bench.train.finetune_gpu --base 5000dev/noirci --train corpus_v15.jsonl --out models/v15
"""

import argparse
import json
import math
import random
import time

import torch

from bench.pii.generators import TYPES

LABELS = ["O"] + [f"{p}-{t}" for t in TYPES for p in ("B", "I")]
L2I = {l: i for i, l in enumerate(LABELS)}


def exemples(docs, tok, fenetre, marge=64):
    enc = tok([d["text"] for d in docs], add_special_tokens=False, return_offsets_mapping=True)
    out = []
    for d, ids, off in zip(docs, enc["input_ids"], enc["offset_mapping"]):
        ents, k, lab = d["entities"], 0, []
        for s, e in off:
            while s < e and d["text"][s].isspace():
                s += 1
            while k < len(ents) and ents[k]["end"] <= s:
                k += 1
            if s >= e:
                lab.append(-100)
            elif k < len(ents) and max(s, ents[k]["start"]) < min(e, ents[k]["end"]):
                t = ents[k]["type"]
                lab.append(-100 if f"B-{t}" not in L2I else L2I[("B-" if s <= ents[k]["start"] else "I-") + t])
            else:
                lab.append(0)
        deb = 0
        while deb < len(ids):
            fin = min(deb + fenetre, len(ids))
            out.append((ids[deb:fin], lab[deb:fin]))
            if fin == len(ids):
                break
            deb += fenetre - marge
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", required=True)
    ap.add_argument("--train", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--epochs", type=float, default=2)
    ap.add_argument("--lr", type=float, default=2e-5)
    ap.add_argument("--batch", type=int, default=32)
    ap.add_argument("--fenetre", type=int, default=380)
    ap.add_argument("--seed", type=int, default=0)
    a = ap.parse_args()
    from transformers import AutoModelForTokenClassification, AutoTokenizer

    random.seed(a.seed)
    torch.manual_seed(a.seed)
    tok = AutoTokenizer.from_pretrained(a.base)
    model = AutoModelForTokenClassification.from_pretrained(
        a.base, num_labels=len(LABELS), id2label=dict(enumerate(LABELS)), label2id=L2I,
        ignore_mismatched_sizes=True).cuda()
    ex = exemples([json.loads(l) for l in open(a.train, encoding="utf-8")], tok, a.fenetre)
    cls = tok.cls_token_id if tok.cls_token_id is not None else tok.bos_token_id
    sep = tok.sep_token_id if tok.sep_token_id is not None else tok.eos_token_id
    decay = [p for n, p in model.named_parameters() if p.ndim > 1]
    reste = [p for n, p in model.named_parameters() if p.ndim <= 1]
    opt = torch.optim.AdamW([{"params": decay, "weight_decay": 0.01}, {"params": reste, "weight_decay": 0}], lr=a.lr, fused=True)
    par_ep = math.ceil(len(ex) / a.batch)
    total = int(par_ep * a.epochs)
    chauffe = max(1, total // 20)
    sched = torch.optim.lr_scheduler.LambdaLR(opt, lambda s: min((s + 1) / chauffe, max(0.0, (total - s) / (total - chauffe))))
    print(f"{len(ex)} fenetres, {total} pas", flush=True)
    model.train()
    pas, t0, moy = 0, time.time(), 0.0
    while pas < total:
        random.shuffle(ex)
        blocs = [sorted(ex[i:i + a.batch * 50], key=lambda x: len(x[0])) for i in range(0, len(ex), a.batch * 50)]
        lots = [b[i:i + a.batch] for b in blocs for i in range(0, len(b), a.batch)]
        random.shuffle(lots)
        for lot in lots:
            if pas >= total:
                break
            n = max(len(x[0]) for x in lot) + 2
            ids = torch.full((len(lot), n), tok.pad_token_id)
            lab = torch.full((len(lot), n), -100)
            att = torch.zeros((len(lot), n), dtype=torch.long)
            for i, (x, y) in enumerate(lot):
                ids[i, :len(x) + 2] = torch.tensor([cls] + x + [sep])
                lab[i, 1:len(y) + 1] = torch.tensor(y)
                att[i, :len(x) + 2] = 1
            with torch.autocast("cuda", dtype=torch.bfloat16):
                logits = model(input_ids=ids.cuda(), attention_mask=att.cuda()).logits
            perte = torch.nn.functional.cross_entropy(logits.float().view(-1, len(LABELS)), lab.cuda().view(-1), ignore_index=-100)
            perte.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            opt.step()
            sched.step()
            opt.zero_grad(set_to_none=True)
            pas += 1
            moy = 0.98 * moy + 0.02 * perte.item()
            if pas % 200 == 0:
                print(f"pas {pas}/{total} perte {moy:.4f} {pas / (time.time() - t0):.1f} pas/s", flush=True)
    model.save_pretrained(a.out)
    tok.save_pretrained(a.out)
    print("FINI", flush=True)


if __name__ == "__main__":
    main()
