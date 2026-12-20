"""Geohash encoding (base32, standard alphabet). Precision 7 is about 153 m x 153 m."""

_BASE32 = "0123456789bcdefghjkmnpqrstuvwxyz"


def encode(lat: float, lng: float, precision: int = 7) -> str:
	if not (-90 <= lat <= 90) or not (-180 <= lng <= 180):
		raise ValueError("latitude must be in [-90, 90] and longitude in [-180, 180]")
	lat_lo, lat_hi = -90.0, 90.0
	lng_lo, lng_hi = -180.0, 180.0
	out = []
	bit, ch, even = 0, 0, True
	while len(out) < precision:
		if even:
			mid = (lng_lo + lng_hi) / 2
			if lng >= mid:
				ch = (ch << 1) | 1
				lng_lo = mid
			else:
				ch <<= 1
				lng_hi = mid
		else:
			mid = (lat_lo + lat_hi) / 2
			if lat >= mid:
				ch = (ch << 1) | 1
				lat_lo = mid
			else:
				ch <<= 1
				lat_hi = mid
		even = not even
		bit += 1
		if bit == 5:
			out.append(_BASE32[ch])
			bit, ch = 0, 0
	return "".join(out)


def bbox(code: str) -> tuple[float, float, float, float]:
	"""(lat_lo, lat_hi, lng_lo, lng_hi) of a geohash cell."""
	lat_lo, lat_hi = -90.0, 90.0
	lng_lo, lng_hi = -180.0, 180.0
	even = True
	for ch in code:
		idx = _BASE32.find(ch)
		if idx < 0:
			raise ValueError(f"Invalid geohash: {code!r}")
		for shift in range(4, -1, -1):
			bit = (idx >> shift) & 1
			if even:
				mid = (lng_lo + lng_hi) / 2
				lng_lo, lng_hi = (mid, lng_hi) if bit else (lng_lo, mid)
			else:
				mid = (lat_lo + lat_hi) / 2
				lat_lo, lat_hi = (mid, lat_hi) if bit else (lat_lo, mid)
			even = not even
	return lat_lo, lat_hi, lng_lo, lng_hi


def neighbours(code: str) -> list[str]:
	"""The cell itself plus its 8 neighbours (fewer at the poles), same precision."""
	lat_lo, lat_hi, lng_lo, lng_hi = bbox(code)
	dlat, dlng = lat_hi - lat_lo, lng_hi - lng_lo
	clat, clng = (lat_lo + lat_hi) / 2, (lng_lo + lng_hi) / 2
	cells = []
	for i in (-1, 0, 1):
		for j in (-1, 0, 1):
			lat = clat + i * dlat
			if not -90 <= lat <= 90:
				continue
			lng = (clng + j * dlng + 180) % 360 - 180
			cell = encode(lat, lng, len(code))
			if cell not in cells:
				cells.append(cell)
	return cells
