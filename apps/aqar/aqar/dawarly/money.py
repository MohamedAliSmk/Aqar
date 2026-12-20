"""Commission maths for دوّرلي deals (PRD FR-3, pricing table). Pure, unit-tested."""


def commission(
	purpose: str | None,
	final_price: float | None,
	rent_pct: float | None,
	sale_pct: float | None,
	fee_paid: float = 0,
) -> tuple[float | None, float]:
	"""(commission in EGP, fee credited) for a closed deal.

	Rent: rent_pct of one month's rent (PRD: half a month = 50%). Sale: sale_pct
	of the price; the PRD leaves the sale rate to a legal review, so with no
	rate set this returns None and ops fill it in by hand.
	The seeker's seriousness fee is taken off the commission, never below 0.
	"""
	pct = {"rent": rent_pct, "sale": sale_pct}.get(purpose or "")
	if not final_price or final_price <= 0 or not pct or pct <= 0:
		return None, 0.0
	gross = round(final_price * pct / 100, 2)
	credit = round(min(max(fee_paid or 0, 0), gross), 2)
	return round(gross - credit, 2), credit
