"""Detections du modele seul, par lots sur GPU : sert a trouver ce qu'il masque en trop.

    python predire_gpu.py modele biais entree.(json|jsonl) sortie.jsonl
"""
import json
import sys

import torch
from transformers import AutoModelForTokenClassification, AutoTokenizer

F, M = 380, 64


def main():
    modele, biais, src, dst = sys.argv[1], float(sys.argv[2]), sys.argv[3], sys.argv[4]
    docs = json.load(open(src, encoding="utf-8")) if src.endswith(".json") else [json.loads(l) for l in open(src, encoding="utf-8")]
    tok = AutoTokenizer.from_pretrained(modele)
    m = AutoModelForTokenClassification.from_pretrained(modele).cuda().eval()
    noms = {int(k): v for k, v in m.config.id2label.items()}
    enc = tok([d["text"] for d in docs], add_special_tokens=False, return_offsets_mapping=True)
    fen = []
    for i, ids in enumerate(enc["input_ids"]):
        a = 0
        while a < len(ids):
            b = min(a + F, len(ids))
            fen.append((i, a, b, a if a == 0 else a + M // 2, b if b == len(ids) else b - M // 2))
            if b == len(ids):
                break
            a += F - M
    lab = [[0] * len(x) for x in enc["input_ids"]]
    fen.sort(key=lambda f: f[2] - f[1])
    for k in range(0, len(fen), 128):
        lot = fen[k:k + 128]
        n = max(b - a for _, a, b, _, _ in lot) + 2
        ids = torch.full((len(lot), n), tok.pad_token_id)
        att = torch.zeros((len(lot), n), dtype=torch.long)
        for j, (i, a, b, _, _) in enumerate(lot):
            ids[j, :b - a + 2] = torch.tensor([tok.cls_token_id] + enc["input_ids"][i][a:b] + [tok.sep_token_id])
            att[j, :b - a + 2] = 1
        with torch.no_grad(), torch.autocast("cuda", dtype=torch.bfloat16):
            s = m(input_ids=ids.cuda(), attention_mask=att.cuda()).logits.float()
        s[..., 0] -= biais
        s = s.argmax(-1).cpu().tolist()
        for j, (i, a, b, g, h) in enumerate(lot):
            lab[i][g:h] = s[j][g - a + 1:h - a + 1]
    with open(dst, "w", encoding="utf-8") as f:
        for d, l, off in zip(docs, lab, enc["offset_mapping"]):
            t, sp = d["text"], []
            for (a, b), x in zip(off, l):
                while a < b and t[a].isspace():
                    a += 1
                if not x or a >= b:
                    continue
                p, _, ty = noms[x].partition("-")
                if sp and sp[-1][2] == ty and p == "I" and not t[sp[-1][1]:a].strip():
                    sp[-1][1] = b
                else:
                    sp.append([a, b, ty])
            for q in sp:
                while q[0] and t[q[0]].isalnum() and t[q[0] - 1].isalnum():
                    q[0] -= 1
                while q[1] < len(t) and t[q[1] - 1].isalnum() and t[q[1]].isalnum():
                    q[1] += 1
            f.write(json.dumps({"id": d["id"], "entities": [{"start": a, "end": b, "type": y} for a, b, y in sp]}) + "\n")
    print(len(docs), "docs", sum(len(l) for l in lab), "jetons")


if __name__ == "__main__":
    main()
