import frappe

no_cache = 1


def get_context(context):
	"""Boot data for the Vue SPA served at /aqar (read by frappe-ui's jinjaBootData)."""
	csrf_token = frappe.sessions.get_csrf_token()
	# get_csrf_token may write the session; commit so the token is persisted on GET.
	frappe.db.commit()
	context.boot = {
		"csrf_token": csrf_token,
		"site_name": frappe.local.site,
		"user": frappe.session.user,
	}
	return context
