"""Recopie les motifs de la reference Python vers src/motifs.js.

Les expressions regulieres ne sont pas retranscrites a la main : une seule
apostrophe courbe mal recopiee et les deux moteurs divergent sans bruit. Elles
restent ecrites en syntaxe Python, src/py.js les traduit a l'execution.

    python extension/generer_motifs.py      # depuis la racine du depot
"""

import json
import re
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RACINE))
sys.dont_write_bytecode = True

from bench.detect import gazetteer, ner_onnx, precision, propagation  # noqa: E402
from bench.detect import regex_layer, tools_filter, vocabulaire  # noqa: E402


def motif(m: re.Pattern):
    return [m.pattern, bool(m.flags & re.IGNORECASE)]


DONNEES = {
    "fenetreContexte": regex_layer._CONTEXT_WINDOW,
    "regex": [[t, *motif(p), c] for t, p, c in regex_layer._PATTERNS],
    "villeContexte": motif(gazetteer._CONTEXT),
    "villeCandidat": motif(gazetteer._CANDIDATE),
    "villeFenetre": gazetteer._WINDOW,
    "apresMontant": motif(vocabulaire._APRES_MONTANT),
    "titres": propagation._TITLES,
    "element": propagation._ITEM,
    "liste": motif(propagation._LISTE),
    "separateur": motif(propagation._SEP),
    "motsListe": sorted(propagation._MOTS_LISTE),
    "casseSuspecte": motif(ner_onnx._MIXED_CASE),
    "invraisemblables": {t: motif(p) for t, p in tools_filter.INVRAISEMBLABLES.items()},
    "motsCourants": sorted(tools_filter.MOTS_COURANTS),
    "separateurOutils": motif(tools_filter.SEPARATEUR_OUTILS),
    "typesEnClair": list(precision.TYPES_EN_CLAIR),
    "naissance": motif(precision.NAISSANCE),
    "naissanceFenetre": precision.FENETRE_NAISSANCE,
    "voie": motif(precision.VOIE),
    "numero": motif(precision.NUMERO),
    "typesNer": sorted(ner_onnx.NOIRCI_TYPES),
    "confirmationNer": {t: motif(p) for t, p in ner_onnx.NOIRCI_CONFIRM.items()},
    "jointures": "".join(sorted(ner_onnx._JOIN_CHARS)),
    "recouvrement": ner_onnx._OVERLAP,
}

lignes = [
    "// FICHIER GENERE par generer_motifs.py depuis bench/detect/ : ne pas editer.",
    "const NoirciMotifs = " + json.dumps(DONNEES, ensure_ascii=True, indent=1) + ";",
    'if (typeof module !== "undefined") module.exports = NoirciMotifs;',
    "globalThis.NoirciMotifs = NoirciMotifs;",
]
(Path(__file__).parent / "src" / "motifs.js").write_text("\n".join(lignes) + "\n", encoding="utf-8")
print(f"{len(DONNEES['regex'])} motifs ecrits dans src/motifs.js")
