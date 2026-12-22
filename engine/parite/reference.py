# -*- coding: utf-8 -*-
"""La reference : bench/detect, detecteur « noirci », dans une configuration figee.

Sans data/vocabulaire.txt local,
pour que le resultat ne depende pas du poste.

En executable : lit un JSONL {"id", "text"} sur l'entree, ecrit un JSONL
{"id", "entities"} sur la sortie.

    python engine/parite/reference.py [--sans-modele] [--vocabulaire F]
"""
import argparse
import json
import os
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RACINE))

ABSENT = RACINE / "engine" / "parite" / "n-existe-pas"


def _limiter_les_fils():
    """NOIRCI_FILS : fils d'inference, pour mesurer sur une machine partagee."""
    fils = os.environ.get("NOIRCI_FILS")
    if not fils:
        return
    import onnxruntime as ort

    origine = ort.InferenceSession

    def session(*args, **kwargs):
        options = ort.SessionOptions()
        options.intra_op_num_threads = int(fils)
        kwargs.setdefault("sess_options", options)
        return origine(*args, **kwargs)

    ort.InferenceSession = session


def preparer(sans_modele=False, vocabulaire=None):
    """La fonction de detection de reference."""
    from bench.detect import ner_onnx
    from bench.detect import vocabulaire as module_vocabulaire
    from bench.detect.run import _noirci

    module_vocabulaire.FICHIER = Path(vocabulaire) if vocabulaire else ABSENT
    module_vocabulaire.charger.cache_clear()
    if sans_modele:
        ner_onnx.detect_noirci = lambda texte: []
    else:
        _limiter_les_fils()
    return _noirci


def dossier_modele():
    """Le modele que la reference charge."""
    from engine.parite.generer_regles import dossier_modele as nom

    return RACINE / "models" / nom()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sans-modele", action="store_true")
    ap.add_argument("--vocabulaire")
    args = ap.parse_args()
    detecter = preparer(args.sans_modele, args.vocabulaire)
    for ligne in sys.stdin:
        doc = json.loads(ligne)
        print(json.dumps({"id": doc["id"], "entities": detecter(doc["text"])},
                         ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
