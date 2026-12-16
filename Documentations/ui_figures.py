#!/usr/bin/env python3
"""Figures 14-16 of the Final PIT document: two web report screenshots side by side, A and B,
each under a bold title and in a thin black frame (the same layout as the first versions).

  node tools/doc_screens.mjs Documentations/ui_screens_v10   # take the six screenshots (server running)
  python Documentations/ui_figures.py [folder]               # default ui_screens_v10; writes fig14_ui.png, fig15_ui.png, fig16_ui.png
"""
import pathlib
import sys

from PIL import Image, ImageDraw, ImageFont

HERE = pathlib.Path(__file__).resolve().parent
W, PANEL, GAP, LEFT, TOP, FRAME = 2168, 1052, 26, 18, 58, 3  # same canvas width and panel size as before

FIGS = {
    "fig14_ui.png": (("fig14a_overview.png", "A. Report Overview & Headline Stat Cards"),
                     ("fig14b_data.png", "B. Data Distribution, 2° World Risk Map & Hotspot Ranking")),
    "fig15_ui.png": (("fig15a_results.png", "A. Results: Dual CV, Baselines & Budget Slider"),
                     ("fig15b_whatif.png", "B. Lab · What if?: Map Selection, Live vs. Tested Score & 11 Sliders")),
    "fig16_ui.png": (("fig16a_history.png", "A. Lab · Run History (Side-by-Side Run Comparison)"),
                     ("fig16b_run.png", "B. Lab · Run the Model (Validated Settings & 51 Clues)")),
}


def font(size):
    for name in ("arialbd.ttf", "C:/Windows/Fonts/arialbd.ttf", "DejaVuSans-Bold.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            pass
    return ImageFont.load_default()


def compose(src, out):
    f = font(27)
    panels = []
    for name, title in FIGS[out]:
        im = Image.open(src / name).convert("RGB")
        inner = PANEL - 2 * FRAME
        im = im.resize((inner, round(im.height * inner / im.width)), Image.LANCZOS)
        panels.append((im, title))
    h = TOP + max(p.height for p, _ in panels) + 2 * FRAME + 18
    canvas = Image.new("RGB", (W, h), "white")
    d = ImageDraw.Draw(canvas)
    for k, (im, title) in enumerate(panels):
        x = LEFT + k * (PANEL + GAP)
        d.text((x + 4, TOP - 10), title, font=f, fill="#191919", anchor="ls")
        d.rectangle([x, TOP, x + PANEL - 1, TOP + im.height + 2 * FRAME - 1], fill="#191919")
        canvas.paste(im, (x + FRAME, TOP + FRAME))
    canvas.save(src / out)
    print("wrote", out, canvas.size)


if __name__ == "__main__":
    src = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / "ui_screens_v10"
    for out in FIGS:
        compose(src, out)
