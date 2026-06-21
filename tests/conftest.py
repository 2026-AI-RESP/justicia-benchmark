from __future__ import annotations

import sys
from pathlib import Path


# The project runs scripts as `python src/<script>.py`, so modules import each other
# flatly (`from config import ...`). Put src/ on the path so pytest resolves them too.
SRC_DIR = Path(__file__).resolve().parents[1] / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))
