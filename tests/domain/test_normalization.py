from wordpdfsync.domain.normalization import normalize_text


def test_normalization_preserves_medical_symbols_and_accents():
    assert normalize_text("β-bloquant   : 5 mg/m² → efficacité") == "β-bloquant : 5 mg/m² → efficacité"


def test_normalization_is_casefolded_but_not_symbol_stripped():
    assert normalize_text("Échographie α") == "échographie α"


def test_normalization_maps_typographic_punctuation_without_removing_symbols():
    assert normalize_text("Le traitement – dit ‘initial’…") == "le traitement - dit 'initial'..."
