// Pending candidates are decided on the side-by-side review page.
frappe.ui.form.on("Dedup Candidate", {
	refresh(frm) {
		frm.add_custom_button(__("Open review queue"), () => frappe.set_route("dedup-review"));
		if (frm.doc.decision !== "pending") return;
		const resolve = (action) =>
			frappe
				.xcall("aqar.api.dedup.resolve", { candidate: frm.doc.name, action })
				.then(() => frm.reload_doc());
		frm.add_custom_button(__("Merge"), () => resolve("merge"), __("Decide"));
		frm.add_custom_button(__("Keep separate"), () => resolve("keep_separate"), __("Decide"));
	},
});
