"""
Location of the upstream InflationResearchStudy checkout (code + scraped data).

Default: data/raw/_upstream (a clone or a symlink to a local checkout).
Override:  INFLATION_UPSTREAM=/path/to/InflationResearchStudy

Importing this module puts the upstream Inflations/Codes on sys.path, so
`import turkey_inflation` and `import tuik_config` resolve to the upstream files.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

UPSTREAM = Path(os.environ.get("INFLATION_UPSTREAM", "data/raw/_upstream")).expanduser().resolve()
CODES = UPSTREAM / "Inflations" / "Codes"
DATAS = UPSTREAM / "InflationItems" / "Datas"
FINAL_REPORTS = UPSTREAM / "Inflations" / "Datas" / "Final_Reports"

if not (CODES / "turkey_inflation.py").exists():
    raise FileNotFoundError(
        f"InflationResearchStudy not found at {UPSTREAM}. Clone it to data/raw/_upstream, "
        "symlink a local checkout there, or set INFLATION_UPSTREAM."
    )

if str(CODES) not in sys.path:
    sys.path.insert(0, str(CODES))
