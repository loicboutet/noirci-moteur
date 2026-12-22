"""Moteur de reversibilite (phase 3, analyse §3).

pseudonymize(text) -> (texte jetonise, table) ; restore(text, table) -> texte.

Decisions d'implementation (2026-07-28, conformes a l'analyse) :
- Jetons TYPE_n (PERSON_1, IBAN_1...), lisibles par le LLM. La consigne
  systeme a injecter cote appelant est fournie (SYSTEM_HINT).
- Coherence : meme valeur -> meme jeton, dans le document ET entre documents
  d'un meme dossier (passer la meme table d'une conversation a l'autre).
- Variantes de personnes : "Jean Dupont", "M. Dupont", "DUPONT", "J. Dupont"
  partagent le jeton PERSON_n (cle = nom de famille normalise : minuscules
  sans accents ; la propagation de la detection garantit que les variantes
  sont detectees, ici on garantit qu'elles partagent le jeton).
- Identifiants : cle = valeur sans espaces (un IBAN groupe par 4 et le meme
  IBAN compact partagent le jeton).
- Restauration par ordre de longueur de jeton decroissante (PERSON_12 avant
  PERSON_1 : piege sous-chaine), tolerante a la casse, au gras markdown et a
  la ponctuation collee. Les jetons jamais restaures sont reportes
  (indice de deformation par le LLM).
- Restauration streaming : StreamRestorer bufferise juste assez pour ne pas
  couper un jeton a cheval entre deux chunks.

La table ne quitte JAMAIS le perimetre du client (garantie produit §1) :
ce module ne fait aucune E/S, l'appelant stocke la table ou il veut.
"""

import re
import unicodedata
from dataclasses import dataclass, field

SYSTEM_HINT = (
    "Le texte contient des jetons d'anonymisation de la forme TYPE_n "
    "(ex. PERSON_1, IBAN_2). Traite chaque jeton comme une valeur exacte et "
    "opaque : recopie-le tel quel, sans le traduire, le decliner ni le "
    "reformuler."
)

_TITLES_RE = re.compile(
    r"^(?:M\.|Mme|Mlle|Me|Dr|Monsieur|Madame|Maître|Maitre)\s+", re.IGNORECASE)


def _strip_accents(s: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", s)
                   if unicodedata.category(c) != "Mn")


def _person_key(value: str) -> str:
    """Cle de coherence d'une personne : nom de famille normalise."""
    v = _TITLES_RE.sub("", value.strip())
    tokens = [t for t in re.split(r"\s+", v) if t and not re.fullmatch(r"[A-Z]\.", t)]
    last = tokens[-1] if tokens else v
    return _strip_accents(last).lower()


def _value_key(etype: str, value: str) -> str:
    if etype == "PERSON":
        return "person:" + _person_key(value)
    return f"{etype.lower()}:" + re.sub(r"[\s\n]", "", value).lower()


@dataclass
class Table:
    """Table valeur ⇄ jeton d'un dossier. Serialisable en dict simple."""
    tokens: dict[str, str] = field(default_factory=dict)   # jeton -> valeur
    _keys: dict[str, str] = field(default_factory=dict)    # cle coherence -> jeton
    _counts: dict[str, int] = field(default_factory=dict)

    def token_for(self, etype: str, value: str) -> str:
        key = _value_key(etype, value)
        if key in self._keys:
            return self._keys[key]
        self._counts[etype] = self._counts.get(etype, 0) + 1
        token = f"{etype}_{self._counts[etype]}"
        self._keys[key] = token
        # on memorise la surface la plus complete (la plus longue) vue
        self.tokens[token] = value
        return token

    def observe(self, token: str, value: str):
        """Garde la surface la plus riche pour la restauration (le jeton
        PERSON_1 restaure 'Jean Dupont', pas 'DUPONT')."""
        if len(value) > len(self.tokens.get(token, "")):
            self.tokens[token] = value

    def to_dict(self) -> dict:
        return {"tokens": dict(self.tokens), "keys": dict(self._keys),
                "counts": dict(self._counts)}

    @classmethod
    def from_dict(cls, d: dict) -> "Table":
        t = cls()
        t.tokens = dict(d["tokens"])
        t._keys = dict(d["keys"])
        t._counts = dict(d["counts"])
        return t


def pseudonymize(text: str, spans: list[dict],
                 table: Table | None = None,
                 types: set[str] | None = None) -> tuple[str, Table]:
    """Remplace les spans detectes par des jetons TYPE_n.

    spans : sortie d'un detecteur (bench.detect.*), non chevauchants.
    table : passer la table du dossier pour la coherence inter-documents.
    types : politique de masquage — ensemble des types A MASQUER (None =
      tous). Les spans d'autres types restent en clair. Attention RGPD :
      une politique partielle affaiblit la garantie (les types laisses en
      clair peuvent re-identifier par recoupement) ; c'est un choix client
      a documenter, pas un defaut.
    """
    table = table or Table()
    out = []
    pos = 0
    for s in sorted(spans, key=lambda s: s["start"]):
        if types is not None and s["type"] not in types:
            continue  # type hors politique : reste en clair
        if s["start"] < pos:
            continue  # chevauchement residuel : premier arrive
        token = table.token_for(s["type"], s["value"])
        table.observe(token, s["value"])
        out.append(text[pos:s["start"]])
        out.append(token)
        pos = s["end"]
    out.append(text[pos:])
    return "".join(out), table


# --------------------------------------------------------------- restauration

_TOKEN_CORE = r"(?:[A-Z][A-Z_]*?_\d+)"


def _token_pattern(table: Table) -> re.Pattern:
    # jetons tries par longueur decroissante : PERSON_12 avant PERSON_1
    alts = sorted(table.tokens, key=len, reverse=True)
    if not alts:
        return re.compile(r"(?!x)x")
    joined = "|".join(re.escape(t) for t in alts)
    # tolerance : gras/italique markdown ou backticks colles au jeton
    return re.compile(rf"(?:\*\*|__|`|\*)?({joined})(?:\*\*|__|`|\*)?",
                      re.IGNORECASE)


def restore(text: str, table: Table) -> tuple[str, dict]:
    """Restaure les jetons -> valeurs. Retourne (texte, rapport).

    rapport = {"restored": n, "unknown": [jetons inconnus rencontres],
               "unused": [jetons de la table jamais vus]} — les 'unused'
    sont l'indice que le LLM a deforme ou omis des jetons.
    """
    seen = set()
    upper = {t.upper(): t for t in table.tokens}

    def _sub(m):
        token = upper.get(m.group(1).upper())
        if token is None:
            return m.group(0)
        seen.add(token)
        return table.tokens[token]

    restored = _token_pattern(table).sub(_sub, text)

    # jetons de forme TYPE_n restants dans le texte restaure = inconnus
    unknown = [m.group(0) for m in re.finditer(_TOKEN_CORE, restored)]
    report = {
        "restored": len(seen),
        "unknown": unknown,
        "unused": sorted(set(table.tokens) - seen),
    }
    return restored, report


class StreamRestorer:
    """Restauration au fil de l'eau (reponse LLM en streaming).

    feed(chunk) -> texte restaurable immediatement ; flush() -> reliquat.
    Bufferise uniquement une fin de chunk qui pourrait etre le debut d'un
    jeton coupe ("PERS" | "ON_1 a signe").
    """

    # longueur max d'un debut de jeton a garder en buffer
    _TAIL = 24
    _PARTIAL = re.compile(r"(?:\*\*|__|`|\*)?[A-Z][A-Z_]{0,18}(?:_\d{0,4})?$")

    def __init__(self, table: Table):
        self.table = table
        self.pattern = _token_pattern(table)
        self.buffer = ""
        self.seen: set[str] = set()
        self._upper = {t.upper(): t for t in table.tokens}

    def _sub(self, m):
        token = self._upper.get(m.group(1).upper())
        if token is None:
            return m.group(0)
        self.seen.add(token)
        return self.table.tokens[token]

    def feed(self, chunk: str) -> str:
        data = self.buffer + chunk
        m = self._PARTIAL.search(data[-self._TAIL:])
        cut = len(data) - (len(data[-self._TAIL:]) - m.start()) if m else len(data)
        ready, self.buffer = data[:cut], data[cut:]
        return self.pattern.sub(self._sub, ready)

    def flush(self) -> str:
        out = self.pattern.sub(self._sub, self.buffer)
        self.buffer = ""
        return out

    def report(self) -> dict:
        return {"restored": len(self.seen),
                "unused": sorted(set(self.table.tokens) - self.seen)}
