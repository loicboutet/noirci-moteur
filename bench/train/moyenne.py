"""Moyenne des poids de plusieurs entrainements partis du meme encodeur.

Deux entrainements se trompent souvent a des endroits differents ; la moyenne
garde ce qu'ils ont en commun, pour la taille et la vitesse d'un seul modele.

    python -m bench.train.moyenne sortie modele1 modele2 [...]
"""
import sys

import torch
from transformers import AutoModelForTokenClassification, AutoTokenizer


def main():
    sortie, noms = sys.argv[1], sys.argv[2:]
    modeles = [AutoModelForTokenClassification.from_pretrained(n, dtype=torch.float32) for n in noms]
    etats = [m.state_dict() for m in modeles]
    moyen = {k: (sum(e[k] for e in etats) / len(etats) if v.is_floating_point() else v)
             for k, v in etats[0].items()}
    modeles[0].load_state_dict(moyen)
    modeles[0].save_pretrained(sortie)
    AutoTokenizer.from_pretrained(noms[0]).save_pretrained(sortie)


if __name__ == "__main__":
    main()
