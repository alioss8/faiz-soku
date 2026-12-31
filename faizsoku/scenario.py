"""Bir senaryonun ekranda gösterilen bütün sayıları. Tutarlar milyar TL."""
from dataclasses import asdict

from faizsoku.bank import NET_INTEREST, SENSITIVE_RATIO, Assumptions, Bulletin, build_items, impact_by_name
from faizsoku.explain import explain
from faizsoku.nii import Side, monthly_nii, nii, nim

BILLION = 1000  # BDDK milyon TL veriyor


def run(bulletin: Bulletin, shock_bp: float, assumptions: Assumptions) -> dict:
    items = build_items(bulletin, assumptions)
    base, shocked = nii(items), nii(items, shock_bp)
    before, after = monthly_nii(items), monthly_nii(items, shock_bp)
    impact = impact_by_name(items, shock_bp)
    sides = {i.name: i.side.value for i in items}
    amounts: dict[str, float] = {}
    for i in items:
        amounts[i.name] = amounts.get(i.name, 0) + i.amount
    result = {
        "period": bulletin.period,
        "shock_bp": shock_bp,
        "base": base / BILLION,
        "shocked": shocked / BILLION,
        "change": (shocked - base) / BILLION,
        "base_nim": nim(items),
        "shocked_nim": nim(items, shock_bp),
        "monthly_change": [(new - old) / BILLION for old, new in zip(before, after, strict=True)],
        "items": [
            {"name": n, "side": sides[n], "amount": amounts[n] / BILLION, "impact": impact[n] / BILLION}
            for n in impact
        ],
        "sensitive_ratio": sensitive_ratio(items, within=3),
        "reported_sensitive_ratio": bulletin.value("rasyolar", SENSITIVE_RATIO, "Rasyo"),
        "reported": bulletin.yearly_flow(NET_INTEREST) / BILLION,
        "assumptions": asdict(assumptions),
    }
    result["explanation"] = explain(result)
    return result


def sensitive_ratio(items, within: int) -> float:
    """BDDK'nın yayınladığı oran: bu sürede faizi yenilenen varlıklar / borçlar, yüzde."""
    amount = {
        side: sum(i.amount for i in items if i.side is side and i.reprices_in <= within and i.beta > 0)
        for side in Side
    }
    return amount[Side.ASSET] / amount[Side.LIABILITY] * 100
