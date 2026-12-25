"""I4: what a workshop approves is « approuvé », never « gelé », outside the archives already published."""

import ast
import re
from pathlib import Path

SOURCES = Path(__file__).parents[1]
# Editions 1 and 2 of the dossier are read again word for word.
PUBLISHED = ("gelées", "Copie des pièces approuvées localement au moment du gel. ")
FROZEN = re.compile(r"\b(gel|gelée?s?|geler)\b", re.IGNORECASE)


def test_no_message_speaks_of_frozen_pieces():
    found = []
    for path in sorted((SOURCES / "src/oxypanel").glob("*.py")):
        for node in ast.walk(ast.parse(path.read_text())):
            if isinstance(node, ast.Constant) and isinstance(node.value, str) and FROZEN.search(node.value):
                if node.value != PUBLISHED[0] and not node.value.startswith(PUBLISHED[1]):
                    found.append((path.name, node.lineno, node.value))
    for path in sorted((SOURCES / "desktop/src").rglob("*.ts*")):
        found += [
            (path.name, n, line) for n, line in enumerate(path.read_text().splitlines(), 1) if FROZEN.search(line)
        ]
    assert not found
