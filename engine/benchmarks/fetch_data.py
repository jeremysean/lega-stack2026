"""Download public datasets into data/ (git-ignored). Sources and licences: docs/datasets.md.

  python benchmarks/fetch_data.py xiamenbus     # 66 MB zip -> data/xiamenbus/XiamenBus (images + head points)

Only datasets with a direct, public download are scripted. Others (PHD on Baidu, Roboflow sets that need an
account, SCUT-HEAD for Kaggle) are described in docs/datasets.md.
"""

from __future__ import annotations

import argparse
import hashlib
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

DATASETS = {
    "xiamenbus": {
        "url": "https://github.com/AIOTGzg/PA-CAE/releases/download/v1.0.0/XiamenBus.zip",
        "size": 66150440,
        "dest": "data/xiamenbus",
        # the zip also holds 2.5 MB density-map CSVs per image (2.7 GB unpacked); we only need images + .mat points
        "skip_suffix": ".csv",
    },
}


def fetch(name: str) -> None:
    d = DATASETS[name]
    dest = ROOT / d["dest"]
    dest.mkdir(parents=True, exist_ok=True)
    z = dest / Path(d["url"]).name
    if not z.exists() or z.stat().st_size != d["size"]:
        print("downloading", d["url"])
        urllib.request.urlretrieve(d["url"], z)
    assert z.stat().st_size == d["size"], f"unexpected size for {z}"
    with zipfile.ZipFile(z) as zf:
        members = [m for m in zf.namelist() if not m.endswith(d["skip_suffix"])]
        for m in members:
            target = (dest / m).resolve()
            if not str(target).startswith(
                str(dest.resolve())
            ):  # refuse path traversal in the archive
                raise SystemExit(f"unsafe path in archive: {m}")
        zf.extractall(dest, members)
    print(
        f"{name}: {len(members)} files in {dest} (sha256 of zip: {hashlib.sha256(z.read_bytes()).hexdigest()[:16]}...)"
    )


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("name", choices=sorted(DATASETS))
    fetch(ap.parse_args().name)
