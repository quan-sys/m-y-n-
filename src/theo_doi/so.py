"""The ledger: the main list, the H1 list and the liquid basket of each real run, written before any result is known.

Nothing here changes the screener. The H1 list is ranked by the screener's own V3 function on a COPY of the gate table.
Folders are only ever added. A mistake is corrected by a new folder whose ``dinh_chinh_cho`` names the wrong one.
"""
from __future__ import annotations

import hashlib
import json
import subprocess
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import pandas as pd

from src.screen import normalized as norm
from src.screen import pipeline
from src.screen.report import unique_run_dir

ROOT = Path(__file__).resolve().parents[2]
LEDGER_DIR = ROOT / "data" / "theo_doi"
RESULT_DIRNAME = "ket_qua"
MAIN, H1, BASKET = "CHINH", "H1", "RO"
OK, NOT_ENOUGH = "OK", "KHONG_DU_DU_LIEU"
COLUMNS = ["nhom", "thu_hang", "ticker", "price_vnd", "norm_pe", "cheap_score", "m_score", "m_score_pct", "icb3_name",
           "quarter", "source", "as_of", "data_status"]
# How a failed download shows up in ``reject_reason`` (the pipeline writes "<exception name>: <message>").
FETCH_ERRORS = ("SourceHTTPError", "SourceSchemaError", "URLError", "HTTPError", "TimeoutError", "timeout", "ConnectionError",
                "ConnectionResetError", "RemoteDisconnected", "IncompleteRead", "SSLError", "ValueError: EMPTY_REAL_RESPONSE")


class LedgerChanged(RuntimeError):
    """A recorded list no longer matches the fingerprint taken when it was written."""


def today_vn() -> str:
    return datetime.now(timezone(timedelta(hours=7))).date().isoformat()


def h1_gates(gates: pd.DataFrame, worst_pct: float) -> pd.DataFrame:
    """Gate table with only the M-Score flag replaced: the ``worst_pct`` highest scores of the day fail."""
    out = gates.copy()
    out["m_score_pct"] = pd.to_numeric(out["m_score"], errors="coerce").rank(pct=True)
    out["m_score_flag"] = out["m_score_pct"].ge(1 - worst_pct)
    return out


def h1_shortlist(result: pipeline.RunResult, config: dict[str, Any]) -> pd.DataFrame:
    gates = h1_gates(result.gates, float(config["TRACK_H1_WORST_MSCORE_PCT"]))
    passing = {row["ticker"] for row in gates.to_dict("records") if not norm.failed_gates(row)}
    return pipeline._rank_v3(result.valuations.copy(), gates, passing, result.coverage.copy(), config)[0]


def lists_table(result: pipeline.RunResult, config: dict[str, Any]) -> pd.DataFrame:
    values = result.valuations
    basket = values[values.data_status.eq("OK")] if not values.empty else values
    parts = []
    for name, frame in ((MAIN, result.shortlist), (H1, h1_shortlist(result, config)), (BASKET, basket)):
        if frame.empty:
            continue
        rank = range(1, len(frame) + 1) if name != BASKET else [None] * len(frame)
        parts.append(frame.reset_index(drop=True).assign(nhom=name, thu_hang=pd.array(rank, dtype="Int64")))
    if not parts:
        return pd.DataFrame(columns=COLUMNS)
    table = pd.concat(parts, ignore_index=True)
    scores = h1_gates(result.gates, float(config["TRACK_H1_WORST_MSCORE_PCT"])).set_index("ticker")
    table["m_score"], table["m_score_pct"] = table.ticker.map(scores.m_score), table.ticker.map(scores.m_score_pct)
    return table.reindex(columns=COLUMNS)


def fetch_error_share(result: pipeline.RunResult) -> float:
    """The larger of: tickers without prices / tickers in scope, and valued tickers with a failed statement download."""
    price = result.coverage.data_status.eq("API_ERROR").sum() / max(result.summary["in_scope"], 1)
    values = result.valuations
    if values.empty:
        return 1.0
    failed = values.reject_reason.fillna("").astype(str).str.startswith(FETCH_ERRORS)
    if "norm_status" in values:  # the annual statements were not loaded
        failed |= values.norm_status.eq("THIEU_DU_LIEU_NAM")
    return float(max(price, failed.mean()))


def code_version(root: Path = ROOT) -> dict[str, Any]:
    def git(*args: str) -> str:
        return subprocess.run(["git", *args], cwd=root, capture_output=True, text=True, check=True).stdout.strip()

    try:
        return {"commit": git("rev-parse", "HEAD"), "co_sua_chua_luu": bool(git("status", "--porcelain", "--", "src", "scripts", "config"))}
    except (OSError, subprocess.CalledProcessError):
        return {"commit": "KHONG_RO", "co_sua_chua_luu": None}


def skip_reason(as_of: str, today: str, replay: bool, config: dict[str, Any]) -> str:
    """Why this run must not enter the ledger; empty when it may."""
    if replay:
        return "đây là lần tính lại từ dữ liệu cũ"
    if as_of != today:
        return f"ngày chạy {as_of} không phải hôm nay ({today})"
    if config["RANK_MODE"] != "NORMALIZED_V3":
        return "bộ lọc đang chạy kiểu cũ (TTM_V2)"
    return ""


def load_entries(root: Path = LEDGER_DIR) -> list[dict[str, Any]]:
    """Every recorded run, oldest first, without those a later folder corrects. Stops if any list was edited."""
    entries = []
    for path in sorted(root.glob("*/thong_tin.json")):
        info = json.loads(path.read_text(encoding="utf-8"))
        content = (path.parent / "danh_sach.csv").read_bytes()
        if hashlib.sha256(content).hexdigest() != info["sha256_danh_sach"]:
            raise LedgerChanged(f"{path.parent.name}/danh_sach.csv đã bị sửa sau khi ghi sổ")
        entries.append({**info, "lan": path.parent.name, "folder": path.parent})
    corrected = {e["dinh_chinh_cho"] for e in entries if e.get("dinh_chinh_cho")}
    return sorted((e for e in entries if e["lan"] not in corrected), key=lambda e: (e["as_of"], e["ghi_luc"]))


def record(result: pipeline.RunResult, config: dict[str, Any], root: Path = LEDGER_DIR) -> tuple[Path, dict[str, Any]]:
    """Add one folder. Official = the first run with enough data in its statement quarter, from TRACK_START on."""
    earlier = load_entries(root) if root.exists() else []
    table = lists_table(result, config)
    share = fetch_error_share(result)
    counts = {name: int(table.nhom.eq(name).sum()) for name in (MAIN, H1, BASKET)}
    enough = share <= float(config["TRACK_MAX_API_ERROR_SHARE"]) and all(counts.values())
    quarter = result.summary["expected_latest_quarter"]
    official = enough and date.fromisoformat(result.as_of) >= date.fromisoformat(str(config["TRACK_START"])) and not any(
        e["chinh_thuc"] and e["quy_bctc"] == quarter for e in earlier)
    content = table.to_csv(index=False, lineterminator="\n").encode("utf-8-sig")
    info = {
        "as_of": result.as_of,
        "ghi_luc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "quy_bctc": quarter,
        "chinh_thuc": bool(official),
        "data_status": OK if enough else NOT_ENOUGH,
        "ty_le_loi_tai": round(share, 4),
        "so_ma": counts,
        "code": code_version(),
        "cau_hinh": config,
        "sha256_danh_sach": hashlib.sha256(content).hexdigest(),
        "dinh_chinh_cho": None,
    }
    root.mkdir(parents=True, exist_ok=True)
    folder = unique_run_dir(root, result.as_of)
    folder.mkdir()
    (folder / "danh_sach.csv").write_bytes(content)
    (folder / "thong_tin.json").write_text(json.dumps(info, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    return folder, info
