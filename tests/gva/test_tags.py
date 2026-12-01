from gva.tags import normalize_asset_tag


def test_normalize_asset_tag():
    for raw in ("ch 2", "CH2", "ch-2", "  Ch - 2 "):
        assert normalize_asset_tag(raw) == "CH-2"
    assert normalize_asset_tag("AHU 3") == "AHU-3"
    # Input that does not look like letters then digits keeps its shape, so an
    # unknown tag stays unknown instead of being guessed into a known one.
    assert normalize_asset_tag("c t 1") == "C T 1"
    assert normalize_asset_tag("") == ""
