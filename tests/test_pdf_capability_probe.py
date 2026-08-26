from tools.pdf_capability_probe import run_probe


def test_pypdf_probe_round_trips_quadpoints_and_properties():
    result = run_probe()

    assert result["pypdf"]["highlight_quadpoints_roundtrip"] is True
    assert result["pypdf"]["custom_color_roundtrip"] is True
    assert result["pypdf"]["opacity_roundtrip"] is True
    assert result["pypdf"]["contents_roundtrip"] is True
    assert result["pypdf"]["underline_builder"] is False
    assert result["pypdf"]["strikeout_builder"] is False
