from bench.harness.score import Span, score


def _doc(doc_id, text, entities):
    return {
        "id": doc_id,
        "text": text,
        "entities": [
            {"start": s, "end": e, "type": t} for (s, e, t) in entities
        ],
    }


TEXT = "M. Jean Dupont vire 500 € sur FR7612345678901234567890123 demain."
#       0123456789...
# "Jean Dupont" = [3, 14), IBAN = [30, 57)


def test_couverture_totale():
    gold = {"d1": _doc("d1", TEXT, [(3, 14, "PERSON"), (30, 57, "IBAN")])}
    pred = {"d1": _doc("d1", TEXT, [(3, 14, "PERSON"), (30, 57, "IBAN")])}
    r = score(gold, pred)
    assert r["global"]["leak_rate"] == 0
    assert r["per_type"]["PERSON"]["exact_f1"] == 1.0
    assert r["per_type"]["IBAN"]["exact_f1"] == 1.0


def test_iban_partiel_est_une_fuite():
    # IBAN masque aux 3/4 -> partial, leak_rate > 0
    gold = {"d1": _doc("d1", TEXT, [(30, 57, "IBAN")])}
    pred = {"d1": _doc("d1", TEXT, [(30, 50, "IBAN")])}
    r = score(gold, pred)
    assert r["per_type"]["IBAN"]["partial"] == 1
    assert r["per_type"]["IBAN"]["covered"] == 0
    assert r["per_type"]["IBAN"]["leak_rate"] == 1.0


def test_entite_ratee():
    gold = {"d1": _doc("d1", TEXT, [(3, 14, "PERSON"), (30, 57, "IBAN")])}
    pred = {"d1": _doc("d1", TEXT, [(3, 14, "PERSON")])}
    r = score(gold, pred)
    assert r["per_type"]["IBAN"]["missed"] == 1
    assert r["global"]["leak_rate"] == 0.5


def test_couverture_par_type_different_compte():
    # le NER tague l'IBAN comme MISC : c'est couvert (pas de fuite),
    # meme si le F1 type-match est nul
    gold = {"d1": _doc("d1", TEXT, [(30, 57, "IBAN")])}
    pred = {"d1": _doc("d1", TEXT, [(30, 57, "MISC")])}
    r = score(gold, pred)
    assert r["per_type"]["IBAN"]["covered"] == 1
    assert r["per_type"]["IBAN"]["exact_f1"] == 0.0


def test_normalisation_titre_et_ponctuation():
    # gold avec "M. " et pred sans : meme span apres normalisation
    gold = {"d1": _doc("d1", TEXT, [(0, 14, "PERSON")])}
    pred = {"d1": _doc("d1", TEXT, [(3, 14, "PERSON")])}
    r = score(gold, pred)
    assert r["per_type"]["PERSON"]["exact_f1"] == 1.0
    assert r["per_type"]["PERSON"]["covered"] == 1


def test_overmask():
    gold = {"d1": _doc("d1", TEXT, [(3, 14, "PERSON")])}
    pred = {"d1": _doc("d1", TEXT, [(3, 14, "PERSON"), (20, 25, "AMOUNT")])}
    r = score(gold, pred)
    assert r["global"]["overmask_rate"] > 0


def test_span_normalized_strip():
    text = " (Jean Dupont), "
    sp = Span(0, 15, "PERSON").normalized(text)
    assert text[sp.start:sp.end] == "Jean Dupont"
