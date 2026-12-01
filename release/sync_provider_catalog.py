"""Regenerate the public template catalogue from the canonical Python directory."""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from abenext_engage.provider_catalog import CATALOG

START = "{# BEGIN GENERATED PUBLIC PROVIDER CATALOG #}"
END = "{# END GENERATED PUBLIC PROVIDER CATALOG #}"


def render_block():
    return START + "\n{% set voice_catalog = " + json.dumps(CATALOG, indent=2, ensure_ascii=False) + " %}\n" + END


def main():
    path = ROOT / "abenext_engage/templates/engage/workspace.html"
    original = path.read_text()
    updated, count = re.subn(re.escape(START) + r"[\s\S]*?" + re.escape(END),
                             lambda _: render_block(), original)
    if count != 1:
        raise SystemExit("Expected exactly one generated provider block")
    if "--check" in sys.argv:
        if updated != original:
            raise SystemExit("Provider catalogue out of sync")
        print("PASS: public template catalogue matches canonical directory")
    else:
        path.write_text(updated)


if __name__ == "__main__":
    main()
