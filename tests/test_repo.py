"""Checks that hold for every integration: manifest, hacs.json, translations and README."""

import json
from pathlib import Path

ROOT = Path(__file__).parent.parent
COMPONENT = ROOT / "custom_components" / "tautulli_extended"


def load(path: Path) -> dict:
    return json.loads(path.read_text())


def keys(value, path=""):
    if not isinstance(value, dict):
        return {path}
    return {key for k, v in value.items() for key in keys(v, f"{path}/{k}")}


def test_manifest():
    manifest = load(COMPONENT / "manifest.json")
    assert manifest["domain"] == "tautulli_extended"
    assert list(manifest)[:2] == ["domain", "name"]
    assert list(manifest)[2:] == sorted(list(manifest)[2:])
    assert load(ROOT / "hacs.json")["name"] == manifest["name"]


def test_translations_match():
    strings = load(COMPONENT / "strings.json")
    for language in ("en", "da"):
        translation = load(COMPONENT / "translations" / f"{language}.json")
        assert keys(translation) == keys(strings), language


def test_readme_lists_every_entity():
    readme = (ROOT / "README.md").read_text().lower()
    entity = load(COMPONENT / "strings.json").get("entity", {})
    missing = [
        item["name"]
        for platform in entity.values()
        for item in platform.values()
        if "{" not in item["name"] and f"| {item['name'].lower()} |" not in readme
    ]
    assert missing == []


def test_brand_folder_holds_only_images_home_assistant_uses():
    """The Marketplace catalog rejects any other file in the folder."""
    allowed = {
        f"{prefix}{kind}{scale}.png"
        for prefix in ("", "dark_")
        for kind in ("icon", "logo")
        for scale in ("", "@2x")
    }
    assert {p.name for p in (COMPONENT / "brand").iterdir()} <= allowed
