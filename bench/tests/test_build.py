import random

from bench.pii.generators import PiiFactory
from bench.synth.build import build_corpus, fill_template
from bench.synth.noise import apply_noise
from bench.synth.templates import NEGATIVES, TEMPLATES_EVAL, TEMPLATES_TRAIN, all_templates


def test_offsets_coherents():
    segments = build_corpus(n=100, seed=7, noise_share=0.3)
    assert len(segments) == 100
    for seg in segments:
        for e in seg["entities"]:
            assert seg["text"][e["start"]:e["end"]] == e["value"], seg["id"]


def test_variantes_meme_personne():
    factory = PiiFactory(seed=3)
    rng = random.Random(3)
    tpl = "Contrat de {person1}. Signature : {person1_v}."
    seg = fill_template(tpl, factory, rng)
    full, variant = seg["entities"]
    # la variante partage le nom de famille avec la forme pleine
    last = full["value"].split()[-1]
    assert last.lower() in variant["value"].lower()


def test_ref_non_etiquete():
    factory = PiiFactory(seed=3)
    rng = random.Random(3)
    seg = fill_template("Facture n° {ref1} pour {person1}.", factory, rng)
    assert [e["type"] for e in seg["entities"]] == ["PERSON"]


def test_noise_preserve_longueur():
    rng = random.Random(5)
    text = "M. Émile Bôrel, IBAN FR7612345678901234567890123, né le 01/02/1990."
    noised = apply_noise(text, rng, rate=0.2)
    assert len(noised) == len(text)
    assert noised != text


def test_tous_les_templates_se_remplissent():
    factory = PiiFactory(seed=11)
    rng = random.Random(11)
    for domain, templates in all_templates("all").items():
        for tpl in templates:
            seg = fill_template(tpl, factory, rng)
            assert seg["entities"], f"{domain}: template sans entites"
            assert "{" not in seg["text"], f"{domain}: slot non rempli"
    for tpl in NEGATIVES:
        seg = fill_template(tpl, factory, rng)
        assert seg["entities"] == [], "negatif avec entites"
        assert "{" not in seg["text"]


def test_splits_disjoints():
    train = {t for tpls in all_templates("train").values() for t in tpls}
    eval_ = {t for tpls in all_templates("eval").values() for t in tpls}
    assert len(train) > 400, "les squelettes LLM doivent etre charges"
    assert eval_
    assert not train & eval_, "un template est dans les deux pools"


def test_linebreak_trap_offsets():
    segs = build_corpus(n=400, seed=13, noise_share=0.0, split="train")
    broken = [e for s in segs for e in s["entities"] if "\n" in e["value"]]
    assert broken, "aucune valeur coupee par saut de ligne sur 400 segments"
    for s in segs:
        for e in s["entities"]:
            assert s["text"][e["start"]:e["end"]] == e["value"]


def test_nouveaux_styles_generateurs():
    # remontees reelles 2026-07-28 : les nouveaux formats doivent apparaitre
    f = PiiFactory(seed=21)
    amounts = {f.amount() for _ in range(200)}
    assert any(a.endswith("EUR") and "." in a for a in amounts), "decimale point EUR"
    assert any(a.endswith("€") for a in amounts)

    f2 = PiiFactory(seed=22)
    addresses = [f2.address() for _ in range(200)]
    assert any(a.startswith("Lieu-dit") for a in addresses)
    assert any("Grande Rue" in a for a in addresses)
    assert any("-" in a.split()[0] for a in addresses), "plage de numeros"

    f3 = PiiFactory(seed=23)
    companies = [f3.company() for _ in range(200)]
    assert any(c.isupper() and " " not in c for c in companies), "marque MAJUSCULES"
    assert any(c.endswith((".FR", ".COM")) for c in companies)

    f4 = PiiFactory(seed=24)
    p = f4.person()
    assert f"{p.last}, {p.first}" in p.variants()


def test_real_values_factory():
    from bench.pii.checksums import siren_valid, tva_fr_valid
    from bench.pii.real_factory import RealValuesFactory

    f = RealValuesFactory(seed=9)
    faker_lasts = set()
    ff = PiiFactory(seed=9)
    for _ in range(50):
        faker_lasts.add(ff.person().last)
    reals = [f.person().last for _ in range(50)]
    # au moins 60 % des noms reels hors du vocabulaire Faker echantillonne
    outside = sum(1 for l in reals if l not in faker_lasts)
    assert outside >= 30, (outside, reals[:10])
    assert siren_valid(f.siren().replace(" ", ""))
    assert tva_fr_valid(f.tva())
    segs = build_corpus(n=30, seed=3, noise_share=0.2, split="eval", values="real")
    for s in segs:
        for e in s["entities"]:
            assert s["text"][e["start"]:e["end"]] == e["value"]
