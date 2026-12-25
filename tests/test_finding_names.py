"""Every finding the analysis can write has one French name, the same in the app and in the dossier."""

import re
from pathlib import Path

from oxypanel.finding_names import title
from oxypanel.verdict import CODES

ROOT = Path(__file__).resolve().parents[1]
WRITTEN = re.compile(r"""finding\(\s*["']([A-Z][A-Z_]+)["']""")


def written_codes():
    """Codes passed to `finding(...)` anywhere in the engine, and those the verdict sorts."""
    sources = [path.read_text(encoding="utf8") for path in (ROOT / "src/oxypanel").glob("*.py")]
    return {code for text in sources for code in WRITTEN.findall(text)} | set().union(*CODES.values())


def app_titles():
    text = (ROOT / "desktop/src/journeyMessages.ts").read_text(encoding="utf8")
    block = text[text.index("const findingMessages") : text.index("\n};\n")]
    return dict(re.findall(r"^  ([A-Z_]+): \{\n    title: '([^']+)'", block, re.MULTILINE))


def test_every_finding_has_the_same_french_name_everywhere():
    codes, app = written_codes(), app_titles()
    assert {"SHEET_FORMAT", "MASK_OCCLUSION", "CLOSE_CUTS"} <= codes
    assert not [code for code in codes if title(code) == code], "printed as a bare code in the dossier"
    assert not codes - set(app), "shown under a generic text in the app"
    assert {code: title(code) for code in codes} == {code: app[code][0].lower() + app[code][1:] for code in codes}
