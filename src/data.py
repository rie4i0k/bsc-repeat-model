"""Load issue_rates.csv: from the audit repo on GitHub, an upload, or the bundled sample."""
from __future__ import annotations

import io
import json
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pandas as pd

from src.model import ROOT, SETTINGS_PATH, load_yaml, validate_rates

SAMPLE_BEFORE = ROOT / "data" / "sample" / "issue_rates_SYNTHETIC_SAMPLE.csv"
SAMPLE_AFTER = ROOT / "data" / "sample" / "issue_rates_after_fix_SYNTHETIC_SAMPLE.csv"


def _get_blocking(url: str, timeout: float) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "bsc-repeat-model"})
    with urllib.request.urlopen(req, timeout=timeout) as r:  # noqa: S310 (fixed https URL from config)
        return r.read()


def _get(url: str, timeout: float) -> bytes:
    """Fetch with a hard overall deadline (urllib's timeout does not cover a stuck DNS lookup)."""
    pool = ThreadPoolExecutor(max_workers=1)
    try:
        return pool.submit(_get_blocking, url, timeout).result(timeout=timeout + 1)
    finally:
        pool.shutdown(wait=False)


def fetch_from_audit(settings: dict | None = None) -> tuple[pd.DataFrame, dict]:
    """Read the audit's published issue_rates.csv plus its metadata (synthetic or real)."""
    settings = settings or load_yaml(SETTINGS_PATH)
    cfg = settings["audit"]
    rates = validate_rates(pd.read_csv(io.BytesIO(_get(cfg["issue_rates_url"], cfg["timeout_seconds"]))))
    try:
        meta = json.loads(_get(cfg["meta_url"], cfg["timeout_seconds"]))
    except Exception:
        meta = {"data_source": "unknown"}
    return rates, meta


def load_sample(path: Path = SAMPLE_BEFORE) -> pd.DataFrame:
    return validate_rates(pd.read_csv(path))


def load_upload(file) -> pd.DataFrame:
    return validate_rates(pd.read_csv(file))
