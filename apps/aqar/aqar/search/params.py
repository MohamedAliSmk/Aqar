"""Search input: validate what the app sends into one SearchParams object.

Both backends (Meilisearch and SQL) read the same SearchParams, so they apply
the same rules. Everything here is pure and unit-tested.
"""

from dataclasses import dataclass, field

from aqar.listings import fields as F

SORTS = ("newest", "cheapest", "nearest")
MAX_PAGE_SIZE = 100
DEFAULT_PAGE_SIZE = 20
MAX_QUERY = 200
MAX_DISTRICTS = 20
# Same box as listing publish: pins outside Egypt are mistakes.
EGYPT_BOUNDS = {"lat": (21.9, 31.8), "lng": (24.6, 37.1)}


class InvalidSearch(ValueError):
	"""Bad input; the message is Arabic and safe to show."""


@dataclass
class SearchParams:
	q: str = ""
	purpose: str | None = None
	districts: list[str] = field(default_factory=list)
	city: str | None = None
	property_type: str | None = None
	price_min: float | None = None
	price_max: float | None = None
	area_min: float | None = None
	area_max: float | None = None
	bedrooms_min: int | None = None
	bedrooms_max: int | None = None
	finishing: list[str] = field(default_factory=list)
	furnished: bool | None = None
	# (south, west, north, east)
	bbox: tuple[float, float, float, float] | None = None
	# Point for "nearest" (defaults to the bbox centre).
	near: tuple[float, float] | None = None
	sort: str = "newest"
	page: int = 1
	page_size: int = DEFAULT_PAGE_SIZE

	@property
	def price_field(self) -> str:
		"""Price column for this search: per-purpose when the purpose is known."""
		return {"rent": "rent_price", "sale": "sale_price"}.get(self.purpose, "price_min")

	@property
	def offset(self) -> int:
		return (self.page - 1) * self.page_size

	def to_dict(self) -> dict:
		return {
			"q": self.q,
			"purpose": self.purpose,
			"districts": self.districts,
			"city": self.city,
			"property_type": self.property_type,
			"price_min": self.price_min,
			"price_max": self.price_max,
			"area_min": self.area_min,
			"area_max": self.area_max,
			"bedrooms_min": self.bedrooms_min,
			"bedrooms_max": self.bedrooms_max,
			"finishing": self.finishing,
			"furnished": self.furnished,
			"bbox": list(self.bbox) if self.bbox else None,
			"sort": self.sort,
			"page": self.page,
			"page_size": self.page_size,
		}


def _blank(v) -> bool:
	return v is None or (isinstance(v, str) and not v.strip())


def _number(name: str, v, lo: float, hi: float, as_int: bool = False):
	if _blank(v):
		return None
	if isinstance(v, bool):
		raise InvalidSearch(f"رقم مش صحيح في {name}.")
	try:
		num = float(str(v).translate(_ARABIC_DIGITS))
	except (TypeError, ValueError):
		raise InvalidSearch(f"رقم مش صحيح في {name}.") from None
	if not lo <= num <= hi:
		raise InvalidSearch(f"رقم مش منطقي في {name}.")
	return int(num) if as_int else num


_ARABIC_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")


def _text(v, limit: int = 140) -> str | None:
	if _blank(v):
		return None
	return " ".join(str(v).split())[:limit]


def _list(v) -> list[str]:
	"""Accept a list, or a comma-separated string (GET query strings)."""
	if _blank(v):
		return []
	if isinstance(v, str):
		v = v.split(",")
	if not isinstance(v, list | tuple):
		raise InvalidSearch("القيم مش صحيحة.")
	out = []
	for item in v:
		t = _text(item)
		if t and t not in out:
			out.append(t)
	return out


def _bool(v) -> bool | None:
	if _blank(v):
		return None
	if isinstance(v, bool):
		return v
	s = str(v).strip().lower()
	if s in ("1", "true", "yes"):
		return True
	if s in ("0", "false", "no"):
		return False
	raise InvalidSearch("قيمة مفروش مش صحيحة.")


def _range(lo, hi, label: str):
	if lo is not None and hi is not None and lo > hi:
		raise InvalidSearch(f"أقل {label} أكبر من أقصى {label}.")


def _in_egypt(lat: float, lng: float) -> bool:
	return (
		EGYPT_BOUNDS["lat"][0] - 1 <= lat <= EGYPT_BOUNDS["lat"][1] + 1
		and EGYPT_BOUNDS["lng"][0] - 1 <= lng <= EGYPT_BOUNDS["lng"][1] + 1
	)


def _bbox(v) -> tuple[float, float, float, float] | None:
	if _blank(v):
		return None
	parts = v.split(",") if isinstance(v, str) else v
	try:
		south, west, north, east = (float(p) for p in parts)
	except (TypeError, ValueError):
		raise InvalidSearch("حدود الخريطة مش صحيحة.") from None
	if not (-90 <= south < north <= 90 and -180 <= west < east <= 180):
		raise InvalidSearch("حدود الخريطة مش صحيحة.")
	return (south, west, north, east)


def _near(lat, lng) -> tuple[float, float] | None:
	if _blank(lat) and _blank(lng):
		return None
	try:
		p = (float(lat), float(lng))
	except (TypeError, ValueError):
		raise InvalidSearch("مكانك مش صحيح.") from None
	if not _in_egypt(*p):
		raise InvalidSearch("مكانك مش في مصر.")
	return p


def clean(data: dict) -> SearchParams:
	"""Validate raw search input (query string or JSON) into SearchParams."""
	if not isinstance(data, dict):
		raise InvalidSearch("البحث مش صحيح.")
	p = SearchParams()
	p.q = _text(data.get("q"), MAX_QUERY) or ""

	purpose = _text(data.get("purpose"))
	if purpose and purpose not in F.PURPOSES:
		raise InvalidSearch("اختار إيجار ولا بيع.")
	p.purpose = purpose

	p.districts = _list(data.get("districts"))
	if len(p.districts) > MAX_DISTRICTS:
		raise InvalidSearch(f"اختار {MAX_DISTRICTS} مناطق بالكتير.")
	p.city = _text(data.get("city"))

	ptype = _text(data.get("property_type"))
	if ptype and ptype not in F.PROPERTY_TYPES:
		raise InvalidSearch("نوع الوحدة مش صحيح.")
	p.property_type = ptype

	price_hi = F.NUMBER_FIELDS["price_egp"][1]
	p.price_min = _number("السعر", data.get("price_min"), 0, price_hi)
	p.price_max = _number("السعر", data.get("price_max"), 0, price_hi)
	_range(p.price_min, p.price_max, "سعر")
	area_hi = F.NUMBER_FIELDS["area_sqm"][1]
	p.area_min = _number("المساحة", data.get("area_min"), 0, area_hi)
	p.area_max = _number("المساحة", data.get("area_max"), 0, area_hi)
	_range(p.area_min, p.area_max, "مساحة")
	rooms_hi = F.NUMBER_FIELDS["bedrooms"][1]
	p.bedrooms_min = _number("الغرف", data.get("bedrooms_min"), 0, rooms_hi, as_int=True)
	p.bedrooms_max = _number("الغرف", data.get("bedrooms_max"), 0, rooms_hi, as_int=True)
	_range(p.bedrooms_min, p.bedrooms_max, "عدد غرف")

	p.finishing = _list(data.get("finishing"))
	if any(f not in F.FINISHINGS for f in p.finishing):
		raise InvalidSearch("التشطيب مش صحيح.")
	p.furnished = _bool(data.get("furnished"))

	p.bbox = _bbox(data.get("bbox"))
	p.near = _near(data.get("lat"), data.get("lng"))

	sort = _text(data.get("sort")) or "newest"
	if sort not in SORTS:
		raise InvalidSearch("الترتيب مش صحيح.")
	if sort == "nearest" and not p.near:
		if not p.bbox:
			raise InvalidSearch("حدد مكانك أو حرّك الخريطة عشان نرتب بالأقرب.")
		s, w, n, e = p.bbox
		p.near = ((s + n) / 2, (w + e) / 2)
	p.sort = sort

	p.page = _number("الصفحة", data.get("page"), 1, 10_000, as_int=True) or 1
	p.page_size = (
		_number("عدد النتايج", data.get("page_size"), 1, MAX_PAGE_SIZE, as_int=True) or DEFAULT_PAGE_SIZE
	)
	return p
