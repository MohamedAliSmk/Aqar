"""Draws the placeholder app icons into frontend/public/icons (PWA) and the
source images for the store apps into frontend/resources (Capacitor).

Placeholder only: the app name and brand are an open PRD question. Replace the
PNGs with real artwork later (same file names and sizes), or change COLOR here
and re-run:  python3 frontend/scripts/make_icons.py
Then regenerate the Android/iOS icons and splash screens:  cd frontend && npm run native:assets
"""

from pathlib import Path

from PIL import Image, ImageDraw

COLOR = (15, 118, 110)  # #0f766e, matches aqar.pwa.DEFAULT_THEME
WHITE = (255, 255, 255)
OUT = Path(__file__).resolve().parent.parent / "public" / "icons"
RESOURCES = Path(__file__).resolve().parent.parent / "resources"


def house(draw: ImageDraw.ImageDraw, size: int, scale: float):
	"""A simple house glyph centred in a size x size canvas, `scale` of its width."""
	w = size * scale
	x0 = (size - w) / 2
	y0 = (size - w) / 2
	roof_h = w * 0.42
	draw.polygon([(x0, y0 + roof_h), (size / 2, y0), (x0 + w, y0 + roof_h)], fill=WHITE)
	body_l, body_r = x0 + w * 0.14, x0 + w * 0.86
	draw.rectangle([body_l, y0 + roof_h - 1, body_r, y0 + w], fill=WHITE)
	door_w = w * 0.22
	draw.rectangle(
		[size / 2 - door_w / 2, y0 + w * 0.66, size / 2 + door_w / 2, y0 + w],
		fill=COLOR,
	)


def icon(size: int, *, maskable: bool, rounded: bool) -> Image.Image:
	big = size * 4  # draw large, then downscale for smooth edges
	img = Image.new("RGBA", (big, big), (0, 0, 0, 0))
	d = ImageDraw.Draw(img)
	if rounded:
		d.rounded_rectangle([0, 0, big - 1, big - 1], radius=big * 0.22, fill=COLOR)
	else:
		d.rectangle([0, 0, big, big], fill=COLOR)
	# Maskable icons may be cropped to a circle: keep the glyph inside the 80% safe zone.
	house(d, big, 0.46 if maskable else 0.56)
	return img.resize((size, size), Image.LANCZOS)


def main():
	OUT.mkdir(parents=True, exist_ok=True)
	icon(192, maskable=False, rounded=True).save(OUT / "icon-192.png")
	icon(512, maskable=False, rounded=True).save(OUT / "icon-512.png")
	icon(512, maskable=True, rounded=False).save(OUT / "maskable-512.png")
	# iOS adds its own rounded corners and ignores transparency.
	icon(180, maskable=False, rounded=False).convert("RGB").save(
		OUT / "apple-touch-icon.png"
	)
	icon(64, maskable=False, rounded=True).save(OUT / "favicon-64.png")
	store_resources()


def splash(size: int, background) -> Image.Image:
	"""Centred glyph on a flat colour; @capacitor/assets crops it for every screen."""
	img = Image.new("RGB", (size, size), background)
	glyph = icon(size // 4, maskable=False, rounded=True)
	img.paste(glyph, ((size - glyph.width) // 2, (size - glyph.height) // 2), glyph)
	return img


def store_resources():
	"""Inputs for `npx capacitor-assets generate` (names and sizes it expects)."""
	RESOURCES.mkdir(parents=True, exist_ok=True)
	# App Store icons can't be transparent.
	icon(1024, maskable=False, rounded=False).convert("RGB").save(
		RESOURCES / "icon-only.png"
	)
	# Android adaptive icon: glyph layer + flat colour layer, glyph in the 66% safe zone.
	fg = Image.new("RGBA", (1024 * 4, 1024 * 4), (0, 0, 0, 0))
	house(ImageDraw.Draw(fg), 1024 * 4, 0.36)
	fg.resize((1024, 1024), Image.LANCZOS).save(RESOURCES / "icon-foreground.png")
	Image.new("RGB", (1024, 1024), COLOR).save(RESOURCES / "icon-background.png")
	splash(2732, WHITE).save(RESOURCES / "splash.png")
	splash(2732, (17, 24, 39)).save(RESOURCES / "splash-dark.png")


if __name__ == "__main__":
	main()
