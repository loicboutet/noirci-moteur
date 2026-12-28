# -*- coding: utf-8 -*-
"""Exporte les regles de la reference Python vers les portages Ruby et Rust.

Les motifs etaient recopies a la main dans chaque langage, et ils avaient
derive : il manquait en Rust des familles entieres de motifs, et la fenetre
de contexte y valait 40 caracteres au lieu de 30. Desormais les motifs, les
fenetres et les listes de types sont LUS dans bench/detect et ecrits dans un
regles.json que Ruby et Rust chargent tel quel. Les portages ne contiennent
plus que les algorithmes.

    python engine/parite/generer_regles.py             # regenere
    python engine/parite/generer_regles.py --verifier  # echoue si perime (CI)

N'a besoin que de la bibliotheque standard.
"""
import inspect
import json
import os
import re
import sys
import types
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RACINE))

# ner_onnx importe numpy en tete de module ; on n'en a pas besoin pour lire
# ses constantes
try:
    import numpy  # noqa: F401
except ImportError:
    sys.modules["numpy"] = types.ModuleType("numpy")

# les regles versionnees portent le modele PAR DEFAUT, pas celui du poste
os.environ.pop("NOIRCI_MODELE_NOM", None)

from bench.detect import (gazetteer, ner_onnx, precision, propagation,  # noqa: E402
                          regex_layer, tools_filter, vocabulaire)

def dossier_modele():
    """Le nom du dossier du modele n'est ecrit qu'a UN endroit, la reference
    (ner_onnx.MODELE_NOIRCI) ; Ruby et Rust le recoivent par regles.json.
    Changer de modele : modifier cette ligne la, puis lancer
    engine/parite/generer_vecteurs.py."""
    return ner_onnx.MODELE_NOIRCI.name


# fichiers de donnees embarques dans le binaire Rust : copies ici parce que
# la construction Docker du binaire ne voit que cli/
DONNEES_RUST = ["gazetteer_communes.txt", "tools_grand_public.txt"]


def _motif(p):
    """{"m": source, "i": insensible a la casse} d'un motif compile."""
    inconnus = p.flags & ~(re.IGNORECASE | re.UNICODE)
    assert not inconnus, f"drapeau non porte sur {p.pattern!r}"
    return {"m": p.pattern, "i": bool(p.flags & re.IGNORECASE)}


def _defaut(fonction, nom):
    return list(inspect.signature(fonction).parameters[nom].default)


def regles():
    motifs = []
    for etype, patron, contexte in regex_layer._PATTERNS:
        motifs.append({"type": etype, **_motif(patron), "contexte": contexte})
    return {
        "_": "Fichier genere par engine/parite/generer_regles.py. Ne pas editer.",
        "motifs": motifs,
        "fenetre_contexte": regex_layer._CONTEXT_WINDOW,
        "commune_candidat": _motif(gazetteer._CANDIDATE),
        "commune_contexte": _motif(gazetteer._CONTEXT),
        "commune_fenetre": gazetteer._WINDOW,
        "titres": propagation._TITLES,
        "liste": _motif(propagation._LISTE),
        "separateur": _motif(propagation._SEP),
        "mots_liste": sorted(propagation._MOTS_LISTE),
        "types_repetes": _defaut(propagation.propagate_exact, "types"),
        "types_enumeration": _defaut(propagation.propagate_enumerations, "types"),
        "casse_suspecte": _motif(ner_onnx._MIXED_CASE),
        "apres_montant": _motif(vocabulaire._APRES_MONTANT),
        "invraisemblables": {t: _motif(p) for t, p in tools_filter.INVRAISEMBLABLES.items()},
        "mots_courants": sorted(tools_filter.MOTS_COURANTS),
        "separateur_outils": _motif(tools_filter.SEPARATEUR_OUTILS),
        "types_en_clair": list(precision.TYPES_EN_CLAIR),
        "naissance": _motif(precision.NAISSANCE),
        "naissance_fenetre": precision.FENETRE_NAISSANCE,
        "voie": _motif(precision.VOIE),
        "numero": _motif(precision.NUMERO),
        "noirci_types": sorted(ner_onnx.NOIRCI_TYPES),
        "noirci_confirme": {t: _motif(p) for t, p in ner_onnx.NOIRCI_CONFIRM.items()},
        "jointures": "".join(sorted(ner_onnx._JOIN_CHARS)),
        "dossier_modele": dossier_modele(),
        # la fenetre que la reference applique a CE modele
        "fenetre_modele": ner_onnx._MODEL_MAX.get(dossier_modele(), ner_onnx._FENETRE),
        "recouvrement": ner_onnx._OVERLAP,
    }


def sorties():
    """[(chemin, contenu attendu)]"""
    texte = json.dumps(regles(), ensure_ascii=False, indent=1) + "\n"
    out = [(RACINE / "engine/ruby/noirci/regles.json", texte.encode()),
           (RACINE / "cli/src/donnees/regles.json", texte.encode())]
    for nom in DONNEES_RUST:
        out.append((RACINE / "cli/src/donnees" / nom,
                    (RACINE / "data" / nom).read_bytes()))
    return out


def main():
    verifier = "--verifier" in sys.argv
    perimes = []
    for chemin, contenu in sorties():
        if chemin.exists() and chemin.read_bytes() == contenu:
            continue
        perimes.append(chemin.relative_to(RACINE))
        if not verifier:
            chemin.parent.mkdir(parents=True, exist_ok=True)
            chemin.write_bytes(contenu)
    if verifier and perimes:
        print("perimes, relancer engine/parite/generer_regles.py :")
        for p in perimes:
            print(f"  {p}")
        sys.exit(1)
    print("a jour" if not perimes else "ecrits : " + ", ".join(map(str, perimes)))


if __name__ == "__main__":
    main()
