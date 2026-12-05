#!/usr/bin/env python3
"""Build the dashboard as a static site for GitHub Pages.

Writes <out>/index.html (ui/index.html as is) and <out>/state.json (only the dashboard's
"story": the same data `kaizentic serve` sends, built from .intent-ci/ and findings/).

    python3 scripts/build_pages.py            # -> site/factory/ (the website's factory page)
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from intent_ci.cases import build_cases  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", default=str(ROOT / "site" / "factory"))
    out = Path(ap.parse_args().out)
    out.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(ROOT / "ui" / "index.html", out / "index.html")
    story = build_cases(ROOT, ROOT / ".intent-ci")
    (out / "state.json").write_text(json.dumps({"story": story}, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    (out / ".nojekyll").write_text("", encoding="utf-8")
    print(f"wrote {out}/index.html and state.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
