"""Deterministic CSV/gzip I/O and UTF-8 console helpers."""

from __future__ import annotations

import gzip
import sys
from pathlib import Path

import pandas as pd


def configure_utf8_console() -> None:
    """Reconfigure stdout/stderr to UTF-8 on Windows/cp1252 consoles."""
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(encoding="utf-8")


def write_deterministic_gzip_csv(
    frame: pd.DataFrame,
    path: str | Path,
    *,
    float_format: str | None = "%.17g",
) -> None:
    """Write a gzipped CSV with mtime=0 and LF line endings for byte-identical reproducibility."""
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    csv_kwargs: dict[str, object] = {"index": False, "lineterminator": "\n"}
    if float_format is not None:
        csv_kwargs["float_format"] = float_format
    payload = frame.to_csv(**csv_kwargs).encode("utf-8")
    with target.open("wb") as raw_handle:
        with gzip.GzipFile(filename="", mode="wb", fileobj=raw_handle, mtime=0) as gz:
            gz.write(payload)
