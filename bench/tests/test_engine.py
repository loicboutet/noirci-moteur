from engine.anonymizer import (StreamRestorer, Table, pseudonymize, restore)


def _spans(text, *marks):
    """marks = (substring, type) ; occurrences successives."""
    spans, pos = [], {}
    for sub, etype in marks:
        i = text.index(sub, pos.get(sub, 0))
        pos[sub] = i + 1
        spans.append({"start": i, "end": i + len(sub), "type": etype, "value": sub})
    return spans


def test_meme_valeur_meme_jeton():
    text = "Jean Dupont écrit. Jean Dupont signe. FR7612345 est son IBAN."
    spans = _spans(text, ("Jean Dupont", "PERSON"), ("Jean Dupont", "PERSON"),
                   ("FR7612345", "IBAN"))
    masked, table = pseudonymize(text, spans)
    assert masked.count("PERSON_1") == 2
    assert "IBAN_1" in masked
    assert "Dupont" not in masked


def test_variantes_partagent_le_jeton():
    text = "Jean Dupont assigne. M. Dupont conteste. DUPONT signe. J. Dupont part."
    spans = _spans(text, ("Jean Dupont", "PERSON"), ("M. Dupont", "PERSON"),
                   ("DUPONT", "PERSON"), ("J. Dupont", "PERSON"))
    masked, table = pseudonymize(text, spans)
    assert masked.count("PERSON_1") == 4
    assert "PERSON_2" not in masked
    # la restauration rend la surface la plus riche
    restored, _ = restore(masked, table)
    assert "Jean Dupont" in restored


def test_coherence_inter_documents():
    t1 = "Contrat de Jean Dupont."
    m1, table = pseudonymize(t1, _spans(t1, ("Jean Dupont", "PERSON")))
    t2 = "Avenant signé par DUPONT."
    m2, table = pseudonymize(t2, _spans(t2, ("DUPONT", "PERSON")), table)
    assert "PERSON_1" in m1 and "PERSON_1" in m2


def test_iban_espace_et_compact_meme_jeton():
    text = "IBAN FR76 1234 5678 9 ou FR76123456789 au choix."
    spans = _spans(text, ("FR76 1234 5678 9", "IBAN"), ("FR76123456789", "IBAN"))
    masked, _ = pseudonymize(text, spans)
    assert masked.count("IBAN_1") == 2


def test_restauration_piege_sous_chaine():
    table = Table()
    for i in range(12):
        table.token_for("PERSON", f"Personne Num{i}")
    text = "PERSON_12 et PERSON_1 sont différents."
    restored, report = restore(text, table)
    assert "Num11" in restored and "Num0" in restored
    assert report["unknown"] == []


def test_restauration_tolerante():
    t = "Dossier de Jean Dupont, IBAN FR7612345."
    masked, table = pseudonymize(
        t, _spans(t, ("Jean Dupont", "PERSON"), ("FR7612345", "IBAN")))
    llm_out = "Le dossier de **PERSON_1** (person_1) référence `IBAN_1`."
    restored, report = restore(llm_out, table)
    assert restored.count("Jean Dupont") == 2
    assert "FR7612345" in restored
    assert report["unused"] == []


def test_jetons_deformes_reportes():
    t = "Jean Dupont et FR7612345."
    masked, table = pseudonymize(
        t, _spans(t, ("Jean Dupont", "PERSON"), ("FR7612345", "IBAN")))
    llm_out = "La personne 1 a payé."  # le LLM a tout deforme
    restored, report = restore(llm_out, table)
    assert report["restored"] == 0
    assert set(report["unused"]) == {"PERSON_1", "IBAN_1"}


def test_streaming_jeton_coupe():
    t = "Jean Dupont vire 50 € depuis FR7612345."
    masked, table = pseudonymize(
        t, _spans(t, ("Jean Dupont", "PERSON"), ("FR7612345", "IBAN")))
    sr = StreamRestorer(table)
    out = sr.feed("Le compte IBA")
    out += sr.feed("N_1 appartient à PERS")
    out += sr.feed("ON_1, c'est confirmé.")
    out += sr.flush()
    assert out == "Le compte FR7612345 appartient à Jean Dupont, c'est confirmé."
    assert sr.report()["unused"] == []


def test_streaming_chunks_dun_caractere():
    t = "Jean Dupont."
    masked, table = pseudonymize(t, _spans(t, ("Jean Dupont", "PERSON")))
    sr = StreamRestorer(table)
    src = "Selon PERSON_1, tout va bien."
    out = "".join(sr.feed(c) for c in src) + sr.flush()
    assert out == "Selon Jean Dupont, tout va bien."


def test_table_serialisable():
    t = "Jean Dupont."
    _, table = pseudonymize(t, _spans(t, ("Jean Dupont", "PERSON")))
    table2 = Table.from_dict(table.to_dict())
    restored, _ = restore("PERSON_1 est là.", table2)
    assert restored == "Jean Dupont est là."


def test_politique_de_types_montants_en_clair():
    text = "Jean Dupont doit verser 4 820,50 € à Sylvie Arnaud avant le 12/06/2026."
    spans = _spans(text, ("Jean Dupont", "PERSON"), ("4 820,50 €", "AMOUNT"),
                   ("Sylvie Arnaud", "PERSON"), ("12/06/2026", "DATE"))
    # politique : masquer les personnes, garder montants et dates en clair
    masked, table = pseudonymize(text, spans, types={"PERSON"})
    assert masked == "PERSON_1 doit verser 4 820,50 € à PERSON_2 avant le 12/06/2026."
    assert set(table.tokens) == {"PERSON_1", "PERSON_2"}
    restored, report = restore(masked, table)
    assert restored == text and report["unused"] == []
