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
}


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
    return raised, unchecked
