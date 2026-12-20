// Overdue دوّرلي requests (no suggestion before the SLA) show in red.
frappe.listview_settings["Search Request"] = {
	add_fields: ["status", "sla_due", "first_suggestion_at"],
	get_indicator(doc) {
		const open = ["paid", "searching"].includes(doc.status);
		if (open && !doc.first_suggestion_at && doc.sla_due && frappe.datetime.str_to_obj(doc.sla_due) < new Date()) {
			return [__("SLA passed"), "red", "sla_due,<," + frappe.datetime.now_datetime()];
		}
		const colours = {
			new: "gray", paid: "orange", searching: "yellow", shortlisted: "blue",
			viewing: "purple", closed_won: "green", closed_lost: "red", refunded: "pink",
		};
		return [__(doc.status), colours[doc.status] || "gray", "status,=," + doc.status];
	},
};
