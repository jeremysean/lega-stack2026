"""Run a Kaggle notebook's code cells locally as one script (for smoke tests). Shell lines (!pip ...) are skipped.
Usage (from lega/): LEGA_SMOKE=1 python training/run_notebook_local.py training/lega_bus_finetune.ipynb
"""

import json
import os
import re
import sys
from pathlib import Path

os.environ.setdefault(
    "YOLO_CONFIG_DIR", str(Path(__file__).resolve().parents[1] / ".cache" / "yolo")
)
os.environ.setdefault("MPLBACKEND", "Agg")
nb = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
src = "\n\n".join(
    c["source"] if isinstance(c["source"], str) else "".join(c["source"])
    for c in nb["cells"]
    if c["cell_type"] == "code"
)
src = re.sub(r"^(\s*)!.*$", r"\1pass", src, flags=re.M)
exec(compile(src, sys.argv[1], "exec"), {"__name__": "__main__"})
