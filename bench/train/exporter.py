"""Export d'un modele entraine : ONNX fp32 -> int8, puis controle.

Meme recette que v14 (voir ner_onnx.py) : QUInt8, par canal, MatMul seulement.
La quantification naive detruit le rappel, d'ou le controle final : on compare
les etiquettes int8 et fp32 jeton par jeton, et on refuse de livrer si plus de
0,3 % des jetons cessent d'etre masques. Une bascule ADDRESS / CITY, elle, ne
fait rien fuir (v14 perdait jusqu'a 0,81 %, sans que personne l'ait mesure).

    python -m bench.train.exporter models/v15 models/onnx-pii-v15 --controle data/bench_real_v0.jsonl
"""

import argparse
import json
import shutil
from pathlib import Path

import numpy as np


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("source")
    ap.add_argument("sortie")
    ap.add_argument("--controle", required=True)
    ap.add_argument("--perte-max", type=float, default=0.003)
    ap.add_argument("--biais-o", type=float, default=0.0,
                    help="retire au score de « rien a masquer » : la prudence se regle dans le "
                         "modele, donc a l'identique dans les quatre moteurs")
    ap.add_argument("--sans-quantifier", nargs="*", default=[], help="motifs de noeuds gardes en fp32")
    ap.add_argument("--tokenizer", help="tokenizer.json a livrer tel quel (celui de l'encodeur d'origine)")
    a = ap.parse_args()

    import onnx
    import onnxruntime as ort
    import torch
    from onnxruntime.quantization import QuantType, quantize_dynamic
    from transformers import AutoModelForTokenClassification, AutoTokenizer

    sortie = Path(a.sortie)
    sortie.mkdir(parents=True, exist_ok=True)
    tok = AutoTokenizer.from_pretrained(a.source)
    model = AutoModelForTokenClassification.from_pretrained(
        a.source, attn_implementation="eager", dtype=torch.float32).eval()

    couche = model.classifier.out_proj if hasattr(model.classifier, "out_proj") else model.classifier
    with torch.no_grad():
        couche.bias[0] -= a.biais_o

    class Logits(torch.nn.Module):
        def __init__(self, m):
            super().__init__()
            self.m = m

        def forward(self, input_ids, attention_mask):
            return self.m(input_ids=input_ids, attention_mask=attention_mask).logits

    x = torch.randint(10, 1000, (2, 24))
    dyn = {0: "lot", 1: "jetons"}
    fp32 = sortie / "model_fp32.onnx"
    torch.onnx.export(Logits(model), (x, torch.ones_like(x)), str(fp32), dynamo=False,
                      input_names=["input_ids", "attention_mask"], output_names=["logits"],
                      dynamic_axes={"input_ids": dyn, "attention_mask": dyn, "logits": dyn},
                      opset_version=17)
    onnx.checker.check_model(str(fp32))
    int8 = sortie / "model_int8.onnx"
    exclus = [n.name for n in onnx.load(str(fp32), load_external_data=False).graph.node
              if n.op_type == "MatMul" and any(m in n.name for m in a.sans_quantifier)]
    quantize_dynamic(str(fp32), str(int8), weight_type=QuantType.QUInt8, per_channel=True,
                     op_types_to_quantize=["MatMul"], nodes_to_exclude=exclus)

    tok.save_pretrained(sortie)
    if a.tokenizer:
        # transformers reecrit le fichier dans une autre forme ; nos quatre
        # moteurs sont valides sur l'original, on le garde s'il est equivalent
        from tokenizers import Tokenizer
        origine = Tokenizer.from_file(a.tokenizer)
        origine.no_truncation()
        for ligne in list(open(a.controle, encoding="utf-8"))[:200]:
            t = json.loads(ligne)["text"]
            assert origine.encode(t, add_special_tokens=False).ids == tok(t, add_special_tokens=False)["input_ids"]
        shutil.copy(a.tokenizer, sortie / "tokenizer.json")
    for f in sortie.iterdir():
        if f.name not in ("tokenizer.json", "model_int8.onnx", "model_fp32.onnx"):
            f.unlink()
    cfg = json.loads((Path(a.source) / "config.json").read_text())
    (sortie / "config.json").write_text(json.dumps(cfg, indent=2, ensure_ascii=False) + "\n")

    s32, s8 = (ort.InferenceSession(str(p), providers=["CPUExecutionProvider"]) for p in (fp32, int8))
    n = ko = perdus = 0
    for ligne in list(open(a.controle, encoding="utf-8"))[:200]:
        ids = tok(json.loads(ligne)["text"], truncation=True, max_length=382)["input_ids"]
        e = {"input_ids": np.array([ids]), "attention_mask": np.ones((1, len(ids)), dtype=np.int64)}
        p32, p8 = (s.run(None, e)[0][0].argmax(-1) for s in (s32, s8))
        n += len(ids)
        ko += int((p32 != p8).sum())
        perdus += int(((p32 != 0) & (p8 == 0)).sum())
    print(f"int8 {int8.stat().st_size / 1e6:.0f} Mo, {ko / n:.2%} de jetons differents, {perdus / n:.2%} cessent d'etre masques")
    fp32.unlink()
    if perdus / n > a.perte_max:
        int8.rename(sortie / "REFUSE_model_int8.onnx")
        raise SystemExit("la compression fait fuir : pas livrable")


if __name__ == "__main__":
    main()
