"""Red flags: warnings that NEVER change numbers and NEVER remove a ticker.

Each flag returns its name only when its inputs exist and the condition holds.
Missing inputs are reported separately in ``flags_unchecked`` so a blank never reads as "clean".
"""
from __future__ import annotations

import math
from typing import Any

FLAG_LABELS_VI = {
    "PE_RAT_THAP": "P/E rất thấp, kiểm tra vì sao rẻ",
    "QUY_GAN_NHAT_LO": "Quý gần nhất lỗ",
    "GIA_GIAM_MANH_12T": "Giá giảm mạnh trong 12 tháng",
    "SO_CP_LECH_VON_DIEU_LE": "Số cổ phiếu lệch vốn góp",
    "LOI_NHUAN_DOT_BIEN": "Lợi nhuận tăng đột biến",
    "LAI_NGOAI_CORE_CAO": "Phần lớn lợi nhuận từ tài chính/thu nhập khác",
    "DONG_TIEN_YEU": "Dòng tiền kinh doanh yếu so với lợi nhuận",
    "QUY_CU": "Đang dùng quý cũ",
    "GIA_LECH_DON_VI": "Giá ngoài khoảng hợp lý, nghi lỗi đơn vị",
    "THIEU_LICH_SU": "Thiếu lịch sử để chấm đủ cổng chất lượng",
    "DINH_CHU_KY": "Biên lợi nhuận cao hơn nhiều so với bình quân 5 năm, có thể đang ở đỉnh chu kỳ",
    "LN_HIEN_TAI_GAP_BINH_QUAN": "Lợi nhuận 4 quý gấp nhiều lần bình quân 5 năm",
    "DAY_CHU_KY": "Biên lợi nhuận thấp hơn nhiều so với bình quân 5 năm, có thể đang ở đáy chu kỳ",
    "PHAT_HANH_NHIEU": "Phát hành thêm nhiều cổ phiếu trong 5 năm",
    "LICH_SU_NGAN": "Chỉ có 3–4 năm dữ liệu để tính bình quân",
    "NGANH_CHU_KY": "Thuộc ngành chu kỳ (chỉ là nhãn, không trừ điểm)",
}

# Cycle-related flags (V3). Informational: they never change a number, a score or the shortlist.
CYCLE_FLAGS = ("DINH_CHU_KY", "LN_HIEN_TAI_GAP_BINH_QUAN", "DAY_CHU_KY", "PHAT_HANH_NHIEU", "LICH_SU_NGAN", "NGANH_CHU_KY")


def _num(value: Any) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def compute_flags(row: dict[str, Any], config: dict[str, Any]) -> tuple[list[str], list[str]]:
    """Return (flags_raised, flags_unchecked)."""
    raised: list[str] = []
    unchecked: list[str] = []

    def check(name: str, inputs: list[Any], condition) -> None:
        values = [_num(value) for value in inputs]
        if any(value is None for value in values):
            unchecked.append(name)
            return
        if condition(*values):
            raised.append(name)

    check("PE_RAT_THAP", [row.get("e_p")], lambda ep: ep > float(config["FLAG_PE_TOO_LOW_EP"]))
    check("QUY_GAN_NHAT_LO", [row.get("latest_quarter_earnings_parent")], lambda e: e < 0)
    check(
        "GIA_GIAM_MANH_12T",
        [row.get("price_change_12m")],
        lambda change: change < -float(config["FLAG_PRICE_DROP_12M"]),
    )
    par = float(config["FLAG_PAR_VALUE_VND"])
    check(
        "SO_CP_LECH_VON_DIEU_LE",
        [row.get("shares_outstanding"), row.get("paid_in_capital_vnd")],
        lambda shares, capital: capital > 0
        and abs(shares / (capital / par) - 1) > float(config["FLAG_SHARE_VS_PAID_IN_TOLERANCE"]),
    )
    check(
        "LOI_NHUAN_DOT_BIEN",
        [row.get("ttm_earnings_parent"), row.get("prior_ttm_earnings_parent")],
        lambda now, before: before > 0 and now > float(config["FLAG_EARNINGS_SPIKE_MULTIPLE"]) * before,
    )
    check(
        "LAI_NGOAI_CORE_CAO",
        [row.get("ttm_financial_income"), row.get("ttm_net_other_income"), row.get("ttm_pbt")],
        lambda fin, other, pbt: pbt > 0
        and (fin + other) > float(config["FLAG_NON_CORE_SHARE_OF_PBT"]) * pbt,
    )
    check(
        "DONG_TIEN_YEU",
        [row.get("annual_cfo"), row.get("annual_npat")],
        lambda cfo, npat: npat > 0 and cfo < float(config["FLAG_WEAK_CFO_TO_NPAT"]) * npat,
    )
    quarter, expected = row.get("quarter"), row.get("expected_quarter")
    if quarter and expected:
        if str(quarter) < str(expected):
            raised.append("QUY_CU")
    else:
        unchecked.append("QUY_CU")
    check(
        "GIA_LECH_DON_VI",
        [row.get("price_vnd")],
        lambda price: not (float(config["FLAG_PRICE_MIN_VND"]) <= price <= float(config["FLAG_PRICE_MAX_VND"])),
    )
    statuses = [str(row.get(key, "")) for key in ("m_score_status", "franchise_status", "fscore_status")]
    if any(status.startswith("UNSCORED") for status in statuses):
        raised.append("THIEU_LICH_SU")
    if "norm_status" in row:
        _cycle_flags(row, config, check, raised)
    return raised, unchecked


def _cycle_flags(row: dict[str, Any], config: dict[str, Any], check, raised: list[str]) -> None:
    multiple = float(config["FLAG_PEAK_MARGIN_MULTIPLE"])
    points = float(config["FLAG_PEAK_MARGIN_MIN_POINTS"]) / 100
    check(
        "DINH_CHU_KY",
        [row.get("ttm_gross_margin"), row.get("norm_gross_margin_avg")],
        lambda now, avg: avg > 0 and now > avg * multiple and now - avg >= points,
    )
    check(
        "LN_HIEN_TAI_GAP_BINH_QUAN",
        [row.get("ttm_earnings_parent"), row.get("norm_earnings_avg")],
        lambda now, avg: avg > 0 and now > avg * float(config["FLAG_TTM_VS_NORM_MULTIPLE"]),
    )
    check(
        "DAY_CHU_KY",
        [row.get("ttm_gross_margin"), row.get("norm_gross_margin_avg")],
        lambda now, avg: avg > 0 and now < avg / multiple,
    )
    check(
        "PHAT_HANH_NHIEU",
        [row.get("paid_in_growth_window"), row.get("share_issue_proceeds_to_equity")],
        lambda growth, proceeds: growth > float(config["FLAG_DILUTION_5Y"])
        and proceeds >= float(config["FLAG_DILUTION_MIN_PROCEEDS_TO_EQUITY"]),
    )
    if row.get("norm_status") == "LICH_SU_NGAN":
        raised.append("LICH_SU_NGAN")
    if row.get("cyclical_industry"):
        raised.append("NGANH_CHU_KY")
