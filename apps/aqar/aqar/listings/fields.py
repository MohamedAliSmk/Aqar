"""The listing draft shape from PRD FR-1, shared by extraction, review and publish."""

PURPOSES = ("rent", "sale")
PROPERTY_TYPES = ("apartment", "duplex", "studio", "villa", "chalet")
FINISHINGS = ("none", "semi", "full", "super_lux")
PAYMENTS = ("cash", "installments", "monthly", "yearly")
ADVERTISER_ROLES = ("owner", "broker")
# Guess: PRD lists elevator / parking / security as examples; these are the
# common extras in Egyptian listings. The frontend has an Arabic label for each.
AMENITIES = (
	"elevator",
	"parking",
	"security",
	"garden",
	"balcony",
	"pool",
	"gym",
	"central_ac",
	"natural_gas",
	"landline",
	"kitchen_appliances",
	"sea_view",
)

TEXT_FIELDS = ("governorate", "city", "district", "compound")
ENUM_FIELDS = {
	"purpose": PURPOSES,
	"property_type": PROPERTY_TYPES,
	"finishing": FINISHINGS,
	"payment": PAYMENTS,
	"advertiser_role": ADVERTISER_ROLES,
}
# name -> (min, max). Ranges reject obvious mistakes (e.g. a price typed in thousands).
NUMBER_FIELDS = {
	"area_sqm": (10, 5000),
	"bedrooms": (0, 20),
	"bathrooms": (0, 20),
	"floor": (-2, 100),  # -1 = basement, 0 = ground floor
	"price_egp": (100, 1_000_000_000),
	"deposit_egp": (0, 1_000_000_000),
}
INT_FIELDS = ("bedrooms", "bathrooms", "floor")

# Fields the review screen must have before publishing. Guess: PRD doesn't
# list required fields; these are what search filters and dedup need.
REQUIRED = (
	"purpose",
	"property_type",
	"governorate",
	"city",
	"district",
	"area_sqm",
	"bedrooms",
	"bathrooms",
	"price_egp",
	"payment",
	"advertiser_role",
)
# Fields the AI fills and the user can see a confidence for.
CONFIDENCE_FIELDS = (
	"purpose",
	"property_type",
	"governorate",
	"city",
	"district",
	"compound",
	"area_sqm",
	"bedrooms",
	"bathrooms",
	"floor",
	"finishing",
	"furnished",
	"price_egp",
	"payment",
	"deposit_egp",
	"advertiser_role",
)
LOW_CONFIDENCE = 0.6

# Follow-up questions in Egyptian Arabic, in the order they are worth asking.
# PRD: at most 2 follow-up questions; the rest is filled on the review screen.
QUESTIONS = {
	"price_egp": "السعر كام بالجنيه؟",
	"district": "الشقة في أنهي منطقة أو حي؟",
	"bedrooms": "الشقة فيها كام أوضة نوم؟",
	"area_sqm": "مساحة الشقة كام متر؟",
	"city": "الشقة في أنهي مدينة؟",
	"bathrooms": "فيها كام حمام؟",
	"payment": "الدفع إزاي؟ كاش ولا تقسيط ولا شهري؟",
	"property_type": "نوعها إيه؟ شقة ولا دوبلكس ولا استوديو؟",
	"governorate": "في أنهي محافظة؟",
	"floor": "في الدور الكام؟",
	"finishing": "التشطيب إيه؟ سوبر لوكس ولا كامل ولا نص تشطيب؟",
}
MAX_QUESTIONS = 2
