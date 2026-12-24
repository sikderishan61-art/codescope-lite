"""Rebuild demo-shop.zip from the demo-shop folder (deterministic). Run after editing the sample:
    python samples/build_demo_zip.py
"""

from __future__ import annotations

import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent


def build(source: Path = HERE / "demo-shop", target: Path = HERE / "demo-shop.zip") -> Path:
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as zf:
        for path in sorted(p for p in source.rglob("*") if p.is_file() and "__pycache__" not in p.parts):
            info = zipfile.ZipInfo(f"demo-shop/{path.relative_to(source).as_posix()}", date_time=(2026, 1, 1, 0, 0, 0))
            info.external_attr = 0o644 << 16
            zf.writestr(info, path.read_bytes())
    return target


if __name__ == "__main__":
    print(build())
