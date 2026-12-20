app_name = "aqar"
app_title = "Aqar"
app_publisher = "Aqar"
app_description = "Egyptian apartment listings: AI listings from voice/text, duplicate detection, Dawarly search"
app_email = "dev@aqar.local"
app_license = "Proprietary"
required_apps = []

# The Vue frontend (repo-root /frontend) builds into aqar/public/frontend and
# aqar/www/aqar.html. It is served at /aqar because /app is Frappe Desk's route.
website_route_rules = [
	{"from_route": "/aqar/<path:app_path>", "to_route": "aqar"},
]
