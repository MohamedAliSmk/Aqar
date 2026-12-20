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
