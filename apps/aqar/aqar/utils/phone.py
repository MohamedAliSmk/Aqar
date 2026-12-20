"""Egyptian mobile number normalisation.

Every phone we store is E.164 (+201XXXXXXXXX), so the same person typing
01001234567, 00201001234567 or ٠١٠٠١٢٣٤٥٦٧ maps to one App User.
"""

import re

# Arabic-Indic (٠-٩) and Eastern Arabic-Indic / Persian (۰-۹) digits.
_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")

# Egyptian mobile prefixes: 010, 011, 012, 015, then 8 digits.
_EG_MOBILE = re.compile(r"^\+201[0125]\d{8}$")


class InvalidPhone(ValueError):
	pass


def normalize_phone(raw: str) -> str:
	"""Return the E.164 form of an Egyptian mobile number or raise InvalidPhone."""
	if not isinstance(raw, str):
		raise InvalidPhone("phone must be a string")
	s = raw.translate(_DIGITS)
	s = re.sub(r"[\s\-().]", "", s)
	if s.startswith("00"):
		s = "+" + s[2:]
	if s.startswith("+"):
		pass
	elif s.startswith("20") and len(s) == 12:
		s = "+" + s
	elif s.startswith("0") and len(s) == 11:
		s = "+2" + s
	elif s.startswith("1") and len(s) == 10:
		s = "+20" + s
	if not _EG_MOBILE.match(s):
		raise InvalidPhone(f"not an Egyptian mobile number: {raw!r}")
	return s
