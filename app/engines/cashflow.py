"""Integer-only order cash-flow planner."""
from collections import defaultdict


PAYMENT_TERMS = {
    # Percentages are applied to revenue at the agreed quote.
    "A": [(0, 30), (6, 30), (12, 40)],
    "B": [(0, 50), (12, 50)],
}


def _validate_schedule(name: str, schedule: list[dict]) -> list[dict]:
    cleaned = []
    for entry in schedule:
        day, amount = entry.get("day"), entry.get("amount")
        if isinstance(day, bool) or not isinstance(day, int) or day < 0:
            raise ValueError(f"{name} day must be a non-negative integer")
        if isinstance(amount, bool) or not isinstance(amount, int) or amount < 0:
            raise ValueError(f"{name} amount must be a non-negative whole-rupee integer")
        cleaned.append({**entry, "day": day, "amount": amount})
    return cleaned


def plan_cashflow(*, qty: int, materials_unit: int, quote: int,
                  terms: str = "A", custom_payments: list[dict] | None = None,
                  material_purchases: list[dict] | None = None,
                  wage_runs: list[dict] | None = None) -> dict:
    """Return material purchase gap and peak gap over all scheduled cash flows.

    Each schedule item uses `{day, amount}` and may include a `purpose` label.
    Default milestone dates (A: days 0/6/12; B: days 0/12), purchase (day 0),
    and weekly wage dates (days 7 and 12) are prototype assumptions because
    the handoff specifies percentages and weekly runs, but not exact dates.
    """
    for name, value in (("qty", qty), ("materials_unit", materials_unit), ("quote", quote)):
        if isinstance(value, bool) or not isinstance(value, int) or value < 0:
            raise ValueError(f"{name} must be a non-negative whole-rupee integer")
    if qty == 0:
        raise ValueError("qty must be greater than zero")

    materials_total = qty * materials_unit
    revenue = qty * quote
    if terms not in {"A", "B", "custom"}:
        raise ValueError("terms must be A, B or custom")
    if terms == "custom":
        if custom_payments is None:
            raise ValueError("custom terms require custom_payments")
        payments = _validate_schedule("payment", custom_payments)
        if sum(p["amount"] for p in payments) != revenue:
            raise ValueError("custom payment amounts must sum to total order revenue")
    else:
        payments = [{"day": day, "amount": revenue * pct // 100,
                     "purpose": "material" if index == 0 else "wage",
                     "milestone_pct": pct}
                    for index, (day, pct) in enumerate(PAYMENT_TERMS[terms])]
        # Allocate any integer remainder to the final installment.
        remainder = revenue - sum(p["amount"] for p in payments)
        payments[-1]["amount"] += remainder

    purchases = _validate_schedule("material purchase", material_purchases or [
        {"day": 0, "amount": materials_total, "purpose": "material"},
    ])
    wages = _validate_schedule("wage run", wage_runs or [
        {"day": 7, "amount": qty * 95 // 2, "purpose": "wage"},
        {"day": 12, "amount": qty * 95 - qty * 95 // 2, "purpose": "wage"},
    ])

    # Material funding gap is measured at the material purchase event only.
    advance_at_purchase = sum(p["amount"] for p in payments if p["day"] <= min(x["day"] for x in purchases))
    material_funding_gap = max(0, materials_total - advance_at_purchase)

    events = defaultdict(lambda: {"inflows": [], "outflows": []})
    for p in payments:
        events[p["day"]]["inflows"].append({**p, "purpose": "buyer_payment"})
    for p in purchases:
        events[p["day"]]["outflows"].append(p)
    for wage in wages:
        events[wage["day"]]["outflows"].append(wage)

    balance = 0
    lowest_balance = 0
    balance_series = []
    for day in sorted(events):
        inflows = sum(item["amount"] for item in events[day]["inflows"])
        outflows = sum(item["amount"] for item in events[day]["outflows"])
        balance += inflows - outflows
        lowest_balance = min(lowest_balance, balance)
        balance_series.append({"day": day, "inflows": inflows, "outflows": outflows,
                               "balance": balance, "inflow_items": events[day]["inflows"],
                               "outflow_items": events[day]["outflows"]})

    return {
        "terms": terms,
        "revenue_total": revenue,
        "materials_total": materials_total,
        "material_funding_gap": material_funding_gap,
        "full_order_peak_gap": max(0, -lowest_balance),
        "balance_series": balance_series,
        "schedules": {"buyer_payments": payments, "material_purchases": purchases,
                      "wage_runs": wages},
        "assumptions": {"buyer_payment_days": [p["day"] for p in payments],
                        "material_purchase_days": [p["day"] for p in purchases],
                        "wage_run_days": [p["day"] for p in wages],
                        "timing_note": "Demo timing defaults; replace with agreed order dates."},
        "suggestions": ["negotiate_higher_advance", "supplier_credit", "group_loan_vote"],
    }
