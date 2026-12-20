// Ops actions on a دوّرلي request (PRD FR-3). Status moves are checked on the server.
frappe.ui.form.on("Search Request", {
	refresh(frm) {
		if (frm.is_new()) return;
		const open = ["paid", "searching", "shortlisted", "viewing"].includes(frm.doc.status);
		show_sla(frm, open);

		if (open) {
			frm.add_custom_button(__("Add Suggestion"), () => {
				frappe.new_doc("Request Suggestion", { request: frm.doc.name, status: "sent" });
			});
			frm.add_custom_button(__("Send Proposed Suggestions"), () => send_proposed(frm));
			frm.add_custom_button(__("Record Deal"), () => {
				frappe.new_doc("Deal", { request: frm.doc.name });
			});
			frm.add_custom_button(__("Refund Fee"), () => refund(frm), __("Actions"));
		}
		frm.add_custom_button(__("Suggestions"), () => {
			frappe.set_route("List", "Request Suggestion", { request: frm.doc.name });
		}, __("View"));
		if (frm.doc.payment) {
			frm.add_custom_button(__("Payment"), () => frappe.set_route("Form", "Payment", frm.doc.payment), __("View"));
		}
		frm.add_custom_button(__("Kanban"), () => frappe.set_route("List", "Search Request", "Kanban", "دوّرلي"), __("View"));
	},
});

function show_sla(frm, open) {
	if (!open || !frm.doc.sla_due || frm.doc.first_suggestion_at) return;
	const due = frappe.datetime.str_to_obj(frm.doc.sla_due);
	const hours = Math.round((due - new Date()) / 36e5);
	if (hours < 0) {
		frm.dashboard.set_headline_alert(__("SLA passed {0} hours ago: no suggestion sent yet. The fee will be refunded automatically.", [-hours]), "red");
	} else {
		frm.dashboard.set_headline_alert(__("First suggestions due in {0} hours", [hours]), hours < 12 ? "orange" : "blue");
	}
}

function send_proposed(frm) {
	frappe.confirm(__("Show all auto-matched (proposed) suggestions to the seeker?"), () => {
		frappe.call("aqar.api.request.ops_send_suggestions", { name: frm.doc.name }).then((r) => {
			frappe.show_alert({ message: __("Sent {0} suggestion(s)", [r.message.sent.length]), indicator: "green" });
			frm.reload_doc();
		});
	});
}

function refund(frm) {
	frappe.prompt(
		{ fieldname: "reason", fieldtype: "Small Text", label: __("Reason"), reqd: 1 },
		(v) => {
			frappe.call("aqar.api.request.ops_refund", { name: frm.doc.name, reason: v.reason }).then(() => {
				frappe.show_alert({ message: __("Refund started"), indicator: "orange" });
				frm.reload_doc();
			});
		},
		__("Refund the seriousness fee"),
		__("Refund"),
	);
}
