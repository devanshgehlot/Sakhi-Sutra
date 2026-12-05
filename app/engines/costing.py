"""Deterministic order costing and buyer-offer evaluation.

All currency values are integer rupees. Overhead uses half-up rounding per
unit; the target is 12% above the floor rounded up to the next Rs 5.
"""
from typing import Literal


def _positive_int(name: str, value: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ValueError(f"{name} must be a non-negative integer number of rupees")
    return value


def compute_costing(
    *, qty: int, materials_unit: int, cutting_rate: int = 12,
    stitching_rate: int = 70, finishing_rate: int = 13,
) -> dict:
    """Compute unit and order costs, floor, target and surplus at quote.

    Overhead is 5% of materials plus stage wages, rounded half up to a whole
    rupee per unit. Target price is floor * 1.12, rounded upward to Rs 5.
    """
    for name, value in (("qty", qty), ("materials_unit", materials_unit),
                        ("cutting_rate", cutting_rate), ("stitching_rate", stitching_rate),
                        ("finishing_rate", finishing_rate)):
        _positive_int(name, value)
    if qty == 0:
        raise ValueError("qty must be greater than zero")

    wages_unit = cutting_rate + stitching_rate + finishing_rate
    overhead_basis = materials_unit + wages_unit
    # 5% = 1/20. Half-up integer rounding avoids floats.
    overhead_unit = (overhead_basis + 10) // 20
    floor_price = materials_unit + wages_unit + overhead_unit
    target_raw = (floor_price * 112 + 99) // 100  # ceil(floor * 1.12)
    target_price = ((target_raw + 4) // 5) * 5
    quote = 280
    return {
        "qty": qty,
        "materials_unit": materials_unit,
        "materials_total": materials_unit * qty,
        "cutting_rate": cutting_rate,
        "stitching_rate": stitching_rate,
        "finishing_rate": finishing_rate,
        "wages_unit": wages_unit,
        "wages_total": wages_unit * qty,
        "overhead_rate_percent": 5,
        "overhead_basis_unit": overhead_basis,
        "overhead_unit": overhead_unit,
        "overhead_total": overhead_unit * qty,
        "floor_price": floor_price,
        "floor_total": floor_price * qty,
        "target_price": target_price,
        "target_total": target_price * qty,
        "quote": quote,
        "quote_revenue": quote * qty,
        "quote_surplus_unit": quote - floor_price,
        "quote_surplus_total": (quote - floor_price) * qty,
    }


def evaluate_offer(*, offer: int, qty: int, floor_price: int) -> dict:
    """Evaluate an offer against the computed floor; never silently approve loss."""
    _positive_int("offer", offer)
    _positive_int("qty", qty)
    _positive_int("floor_price", floor_price)
    if qty == 0:
        raise ValueError("qty must be greater than zero")
    profit_unit = offer - floor_price
    total = profit_unit * qty
    requires_override = profit_unit < 0
    status: Literal["loss", "below_target", "at_or_above_target"] = (
        "loss" if requires_override else "at_or_above_target"
    )
    return {
        "offer": offer,
        "qty": qty,
        "floor_price": floor_price,
        "profit_unit": profit_unit,
        "total": total,
        "status": status,
        "requires_override": requires_override,
        "loss": {"unit": -profit_unit, "total": -total} if requires_override else None,
        "warning": ({"code": "below_cost", "message_data": {
            "loss_per_unit": -profit_unit, "loss_total": -total,
        }} if requires_override else None),
    }


def recompute_material_cost(*, qty: int, old_materials_unit: int,
                            new_materials_unit: int, quote: int = 280) -> dict:
    """Recompute scenario S3 and report old/new quote surplus."""
    old = compute_costing(qty=qty, materials_unit=old_materials_unit)
    new = compute_costing(qty=qty, materials_unit=new_materials_unit)
    return {
        "old": {"materials_unit": old_materials_unit, "floor_price": old["floor_price"],
                "quote_surplus_unit": quote - old["floor_price"],
                "quote_surplus_total": (quote - old["floor_price"]) * qty},
        "new": {"materials_unit": new_materials_unit, "floor_price": new["floor_price"],
                "quote_surplus_unit": quote - new["floor_price"],
                "quote_surplus_total": (quote - new["floor_price"]) * qty},
    }
