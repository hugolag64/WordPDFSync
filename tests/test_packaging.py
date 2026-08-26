from pathlib import Path


ROOT = Path(__file__).parents[1]


def test_portable_build_targets_expected_windows_layout() -> None:
    script = (ROOT / "scripts" / "build_portable.ps1").read_text(encoding="utf-8")
    assert "--windowed" in script
    assert "--onedir" in script
    assert "dist\\WordPdfSync\\WordPdfSync.exe" in script
    assert "icuuc.dll" in script
    assert "$originalPath" in script


def test_installer_does_not_delete_user_data() -> None:
    installer = (ROOT / "installer" / "WordPdfSync.iss").read_text(encoding="utf-8")
    assert "{app}" in installer
    assert "%LOCALAPPDATA%" not in installer
