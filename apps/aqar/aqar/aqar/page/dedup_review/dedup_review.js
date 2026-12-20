// Ops review queue for possible duplicate listings (PRD: score 45-74).
// Shows the new listing's photos next to the existing unit's photos, with
// Merge / Keep separate buttons. Server side: aqar.api.dedup.

frappe.pages["dedup-review"].on_page_load = function (wrapper) {
	const page = frappe.ui.make_app_page({
		parent: wrapper,
		title: "مراجعة التكرار",
		single_column: true,
	});
	page.set_secondary_action("تحديث", () => load());
	const $body = $('<div class="aqar-dedup" dir="rtl"></div>').appendTo(page.main);

	const esc = (v) => frappe.utils.escape_html(v == null ? "" : String(v));
	const SIGNALS = {
		images: "الصور",
		distance: "المسافة",
		floor_area: "الدور + المساحة",
		description: "الوصف",
		identity: "نفس الرقم / العمارة",
	};

	function photos(urls) {
		if (!urls || !urls.length) return '<p class="text-muted">مفيش صور</p>';
		return `<div class="aqar-dedup-photos">${urls
			.filter((u) => /^(https:\/\/|\/)/.test(u))
			.map((u) => `<a href="${esc(u)}" target="_blank" rel="noopener"><img src="${esc(u)}" loading="lazy"></a>`)
			.join("")}</div>`;
	}

	function unitFacts(u) {
		const parts = [
			u.district,
			u.compound,
			u.bedrooms != null ? `${u.bedrooms} أوض` : null,
			u.area_sqm ? `${u.area_sqm} متر` : null,
			u.floor != null ? `الدور ${u.floor}` : "الدور مش معروف",
		];
		return parts.filter(Boolean).map(esc).join(" · ");
	}

	function listingLines(listings) {
		return (listings || [])
			.map(
				(l) =>
					`<li><a href="/app/listing/${encodeURIComponent(l.name)}">${esc(l.title || l.name)}</a>
					 · ${l.advertiser_role === "owner" ? "مالك" : "وسيط"} · ${esc(format_currency(l.price_egp, "EGP"))}</li>`
			)
			.join("");
	}

	function signals(s) {
		return Object.keys(SIGNALS)
			.map((k) => `<span class="badge">${SIGNALS[k]}: ${esc((s[k] || {}).points ?? 0)}</span>`)
			.join(" ");
	}

	function card(c) {
		const u = c.candidate_unit;
		const distance = (c.signals.distance || {}).distance_m;
		return `
		<div class="frappe-card aqar-dedup-card" data-name="${esc(c.name)}">
			<div class="aqar-dedup-head">
				<b>الدرجة ${esc(c.score)}</b>
				${distance != null ? `<span class="text-muted">· المسافة ${esc(distance)} متر</span>` : ""}
				<div>${signals(c.signals)}</div>
			</div>
			<div class="aqar-dedup-sides">
				<div>
					<h5>الإعلان الجديد</h5>
					<p><a href="/app/listing/${encodeURIComponent(c.listing.name)}">${esc(c.listing.title || c.listing.name)}</a></p>
					<p class="text-muted">${unitFacts(c.new_unit)}</p>
					${photos(c.new_unit.photos)}
					<p class="aqar-dedup-desc">${esc(c.listing.description)}</p>
				</div>
				<div>
					<h5>الوحدة الموجودة</h5>
					<p><a href="/app/property-unit/${encodeURIComponent(u.name)}">${esc(u.name)}</a></p>
					<p class="text-muted">${unitFacts(u)}</p>
					${photos(u.photos)}
					<ul>${listingLines(u.listings)}</ul>
				</div>
			</div>
			<div class="aqar-dedup-actions">
				<button class="btn btn-primary btn-sm" data-action="merge">نفس الشقة: ادمج</button>
				<button class="btn btn-default btn-sm" data-action="keep_separate">شقتين مختلفين: سيبهم منفصلين</button>
			</div>
		</div>`;
	}

	function load() {
		$body.html('<p class="text-muted">بنحمّل...</p>');
		frappe
			.call({ method: "aqar.api.dedup.queue", args: { limit: 20 }, type: "GET" })
			.then(({ message: rows }) => {
				if (!rows.length) {
					$body.html('<p class="text-muted">مفيش حاجة مستنية مراجعة.</p>');
					return;
				}
				$body.html(rows.map(card).join(""));
			});
	}

	$body.on("click", "[data-action]", function () {
		const $card = $(this).closest(".aqar-dedup-card");
		$card.find("button").prop("disabled", true);
		frappe
			.xcall("aqar.api.dedup.resolve", { candidate: $card.data("name"), action: $(this).data("action") })
			.then(() => {
				frappe.show_alert({ message: "اتسجل", indicator: "green" });
				load();
			})
			.catch(() => $card.find("button").prop("disabled", false));
	});

	$(`<style>
		.aqar-dedup-card { padding: 16px; margin-bottom: 16px; }
		.aqar-dedup-head { margin-bottom: 12px; display: flex; flex-wrap: wrap; gap: 8px; align-items: center; }
		.aqar-dedup-sides { display: grid; grid-template-columns: 1fr 1fr; gap: 16px; }
		.aqar-dedup-photos { display: grid; grid-template-columns: repeat(3, 1fr); gap: 4px; margin: 8px 0; }
		.aqar-dedup-photos img { width: 100%; aspect-ratio: 1; object-fit: cover; border-radius: 6px; }
		.aqar-dedup-desc { white-space: pre-wrap; font-size: 12px; color: var(--text-muted); }
		.aqar-dedup-actions { margin-top: 12px; display: flex; gap: 8px; }
	</style>`).appendTo(wrapper);

	load();
};
