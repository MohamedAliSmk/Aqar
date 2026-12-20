app_name = "aqar"
app_title = "Aqar"
app_publisher = "Aqar"
app_description = (
	"Egyptian apartment listings: AI listings from voice/text, duplicate detection, Dawarly search"
)
app_email = "dev@aqar.local"
app_license = "Proprietary"
required_apps = []

# The Vue frontend (repo-root /frontend) builds into aqar/public/frontend and
# aqar/www/m.html. It is served at /m because /app is Frappe Desk's route.
website_route_rules = [
	{"from_route": "/m/<path:app_path>", "to_route": "m"},
]

after_install = "aqar.setup.install.after_install"
after_migrate = "aqar.setup.install.after_migrate"

# Row-level access for app users (see aqar/permissions.py).
_OWNED = {
	"App User": "app_user_query",
	"Listing": "listing_query",
	"Search Request": "search_request_query",
	"Payment": "payment_query",
	"Favorite": "favorite_query",
	"Listing Report": "listing_report_query",
	"Request Suggestion": "request_suggestion_query",
}

permission_query_conditions = {dt: f"aqar.permissions.{fn}" for dt, fn in _OWNED.items()}
has_permission = {dt: "aqar.permissions.has_permission" for dt in _OWNED}

scheduler_events = {
	"daily": ["aqar.listings.tasks.expire_listings"],
	"hourly": ["aqar.dawarly.tasks.check_sla"],
}
