"""Gazetteer des denominations d'entreprises (SIRENE, licence ouverte).

Reponse au dernier mur mesure : COMPANY ~52 % de fuite sur correspondance
reelle (audit 2026-07-29), essentiellement des societes tierces citees en
prose, sans forme juridique ni declencheur.

Source : base SIRENE StockUniteLegale (INSEE via data.gouv.fr), unites
ACTIVES uniquement : 6,3 M de denominations multi-mots + 970 k mono-mots
distinctifs (frequence <= 3 dans la base : un mono-mot porte par des
milliers d'entreprises est un mot commun, pas un nom propre).

Stockage SQLite (423 Mo, index primaire) : lookup O(log n) sans charger en
memoire, et directement deployable dans une app Rails 8. Les candidats sont
extraits du texte (sequences capitalisees), donc le cout est proportionnel
au document, pas au gazetteer.

Regle de decision, calquee sur le gazetteer communes :
- denomination MULTI-mots trouvee dans SIRENE -> decide seule
- MONO-mot -> exige un declencheur de contexte (societe, agence, chez,
  editeur, prestataire, client, fournisseur, partenaire, plateforme...)
"""

import re
import sqlite3
import unicodedata
from functools import lru_cache
from pathlib import Path

DB = Path(__file__).resolve().parents[2] / "data" / "gazetteer_sirene.db"

_CONTEXT = re.compile(
    r"(?:soci[eé]t[eé]|agence|entreprise|[eé]tablissement|cabinet|\bchez\b|"
    r"[eé]diteur|prestataire|fournisseur|partenaire|client|plateforme|"
    r"outil|logiciel|solution|groupe|filiale|concurrent|via|avec)\s*$",
    re.IGNORECASE)
_WINDOW = 40

# sequences de mots capitalises ou tout-majuscules (2 a 5 mots)
_CANDIDATE = re.compile(
    r"\b[A-ZÀ-ÖØ-Þ][\wÀ-ÿ&'’.-]*(?:[ -][A-ZÀ-ÖØ-Þ0-9][\wÀ-ÿ&'’.-]*){0,4}")


# mots communs francais : une denomination faite UNIQUEMENT de ces mots
# ("LE PETIT CHAT" est une vraie societe au RCS) ne decide pas seule.
_COMMON = set("""LE LA LES UN UNE DES DU DE AU AUX ET OU EN PAR POUR AVEC SANS
SOUS SUR DANS CHEZ NOUS VOUS ILS ELLE CE CETTE CES MON MA MES TON TA SON SA
NOTRE VOTRE LEUR TOUT TOUS TOUTE PETIT PETITE GRAND GRANDE BON BONNE BEAU
BELLE NOUVEAU NOUVELLE VIEUX JEUNE PREMIER DERNIER MAISON JARDIN CHAT CHIEN
FLEUR SOLEIL LUNE ETOILE MER MONT VILLE VILLAGE RUE PLACE PONT PORTE MOULIN
FERME CHATEAU EGLISE ECOLE MARCHE CAFE BAR RESTAURANT HOTEL BOUTIQUE ATELIER
GARAGE TAXI PLOMBERIE PEINTURE COIFFURE BOULANGERIE PHARMACIE PRESSING PIZZA
PIZZERIA PROJET SERVICE SERVICES CONSEIL CONSEILS SOCIETE ENTREPRISE AGENCE
CABINET GROUPE FRANCE PARIS BONJOUR MERCI SUITE POINT REUNION EQUIPE CLIENT
FACTURE DEVIS CONTRAT MAIL SITE WEB TEST PROD JOUR SEMAINE MOIS ANNEE""".split())


def _distinctive(candidate: str) -> bool:
    """Vrai si le nom contient au moins un mot qui n'est pas un mot commun."""
    return any(w not in _COMMON for w in _norm(candidate).split())


def _norm(s: str) -> str:
    s = unicodedata.normalize("NFD", s.upper())
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    return re.sub(r"[^A-Z0-9]+", " ", s).strip()


@lru_cache(maxsize=1)
def _con():
    if not DB.exists():
        return None
    con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True, check_same_thread=False)
    return con


@lru_cache(maxsize=20000)
def _lookup(name: str):
    con = _con()
    if con is None:
        return None
    row = con.execute("SELECT mono FROM co WHERE name = ?", (name,)).fetchone()
    return row[0] if row else None


# ESSAI ECARTE (2026-07-30) : une passe sur les tokens en minuscules
# rattrapait 1 point de rappel COMPANY mais faisait chuter la precision
# de 0,72 a 0,58 et doublait le sur-masquage. Le modele est la bonne
# reponse pour les marques en prose, pas le gazetteer.

def detect(text: str) -> list[dict]:
    spans = []
    for m in _CANDIDATE.finditer(text):
        surface = m.group(0).rstrip(".,;:!?)")
        words = surface.split()
        # essaie du plus long au plus court prefixe de mots
        for n in range(min(len(words), 5), 0, -1):
            candidate = " ".join(words[:n])
            if len(candidate) < 4:
                break
            mono = _lookup(_norm(candidate))
            if mono is None:
                continue
            # mono=2 : marque tech (Wikidata) ; mono=3 : mono-mot SIRENE qui
            # n'est NI un mot du dictionnaire NI un prenom (QONTO, PENNYLANE)
            # -> tous deux decident seuls des 5 caracteres.
            # mono=1 : mot commun ou prenom -> contexte requis.
            if mono in (2, 3) and len(candidate) >= 5 and _distinctive(candidate):
                pass
            elif mono in (1, 2, 3) or not _distinctive(candidate):
                before = text[max(0, m.start() - _WINDOW):m.start()]
                if not _CONTEXT.search(before):
                    break
            candidate = candidate.rstrip(".,;:!?)")
            end = m.start() + len(candidate)
            spans.append({"start": m.start(), "end": end,
                          "type": "COMPANY", "value": text[m.start():end]})
            break

    return spans
