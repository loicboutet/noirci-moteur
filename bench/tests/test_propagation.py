from bench.detect.propagation import propagate
from bench.detect.regex_layer import detect as regex_detect


def _person(start, end, value):
    return {"start": start, "end": end, "type": "PERSON", "value": value}


def test_propagation_variantes():
    text = ("Jean Dupont assigne la société. Plus loin, M. Dupont conteste. "
            "DUPONT persiste. J. Dupont signe.")
    spans = [_person(0, 11, "Jean Dupont")]
    extra = propagate(text, spans)
    values = [e["value"] for e in extra]
    assert "M. Dupont" in values
    assert "DUPONT" in values
    assert "J. Dupont" in values


def test_pas_de_match_minuscule():
    # patronyme mot commun : "petit" en minuscules ne doit PAS matcher
    text = "Paul Petit signe. Le petit jardin est calme. Petit confirme."
    extra = propagate(text, [_person(0, 10, "Paul Petit")])
    values = [e["value"] for e in extra]
    assert "petit" not in [v.lower() for v in values if v.islower()]
    assert "Petit" in values


def test_pas_de_doublon_sur_span_existant():
    text = "Jean Dupont et Jean Dupont."
    spans = [_person(0, 11, "Jean Dupont"), _person(15, 26, "Jean Dupont")]
    extra = propagate(text, spans)
    assert extra == []


def test_accents_strippes():
    text = "Mme Hélène Bérard réclame. BERARD confirme."
    extra = propagate(text, [_person(0, 17, "Mme Hélène Bérard")])
    assert "BERARD" in [e["value"] for e in extra]


def test_regex_dates_et_montants():
    found = {(e["type"], e["value"])
             for e in regex_detect("Le 12/03/2024, virement de 1 500,00 € puis le 3 août 2025.")}
    assert ("DATE", "12/03/2024") in found
    assert ("DATE", "3 août 2025") in found
    assert ("AMOUNT", "1 500,00 €") in found


def test_repair_case():
    from bench.detect.ner_onnx import repair_case

    assert repair_case("ArtHur FerRand et MARÉChAL") == "Arthur Ferrand et Maréchal"
    t = "DUPONT signe avec Jean Dupont et iPhone"
    assert repair_case(t) == t.replace("iPhone", "Iphone")
    assert len(repair_case("aBcDeF gHi")) == len("aBcDeF gHi")
