"""The دوّرلي request status machine (PRD FR-3). Pure, unit-tested.

new -> paid -> searching -> shortlisted -> viewing -> closed_won / closed_lost / refunded

GUESS (PRD lists the states, not the moves): the moves below. A request can go
back from viewing to shortlisted/searching (the seeker didn't like the flat),
can be lost from any open state, and can be refunded until it's won (the
refund policy itself is an open legal question in the PRD). A deal can close
an open request at any stage (ops may find the flat outside the app).

The machine says which moves exist; the Search Request controller also says
who may make them: only the payment flow moves to paid/refunded and only a
Deal moves to closed_won, so a Kanban drag can't fake either.
"""

STATUSES = (
	"new",
	"paid",
	"searching",
	"shortlisted",
	"viewing",
	"closed_won",
	"closed_lost",
	"refunded",
)
# Paid and still being worked: auto-matching and the SLA apply to these.
OPEN = ("paid", "searching", "shortlisted", "viewing")
CLOSED = ("closed_won", "closed_lost", "refunded")
# Before the first suggestion: the 48-hour SLA clock is running.
AWAITING_FIRST = ("paid", "searching")

TRANSITIONS: dict[str, tuple[str, ...]] = {
	"new": ("paid", "closed_lost"),
	"paid": ("searching", "shortlisted", "closed_won", "closed_lost", "refunded"),
	"searching": ("shortlisted", "closed_won", "closed_lost", "refunded"),
	"shortlisted": ("searching", "viewing", "closed_won", "closed_lost", "refunded"),
	"viewing": ("shortlisted", "searching", "closed_won", "closed_lost", "refunded"),
	"closed_won": (),
	"closed_lost": (),
	"refunded": (),
}

LABELS_AR = {
	"new": "مستني الدفع",
	"paid": "اتدفع",
	"searching": "بندوّر",
	"shortlisted": "فيه ترشيحات",
	"viewing": "معاينة",
	"closed_won": "اتقفلت الصفقة",
	"closed_lost": "اتقفل",
	"refunded": "الفلوس رجعت",
}


class InvalidTransition(ValueError):
	pass


def can_move(old: str | None, new: str) -> bool:
	if new not in STATUSES:
		return False
	if old is None or old == new:
		return True
	return new in TRANSITIONS.get(old, ())


def check(old: str | None, new: str):
	if not can_move(old, new):
		raise InvalidTransition(f"Can't move a دوّرلي request from {old} to {new}")


def is_open(status: str) -> bool:
	return status in OPEN
