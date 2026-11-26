"""Build the handwritten homepage name (html/_home-name.md) from name.pdf.

    python3 html/handwriting/build.py

name.pdf is a GoodNotes page exported as PDF (ballpoint pen, black, blank paper), so
each pen stroke is a vector path. Needs pdftocairo (brew install poppler).

Output: one <path> per stroke in writing order, stroke="currentColor" (so it follows
--ink in light, dark, and paper), coordinates scaled so the viewBox is 290 units wide
(the homepage column), and per-stroke --t (start) and --d (duration) for the draw-in
in html/custom.scss. The numbers below are for this name.pdf; a new export needs its
strokes listed again (print them with sample() from strokes.py) and these redone.
"""
import math
import re
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from strokes import centerline, filled, sample, strokes  # noqa: E402

OUT = HERE.parent / "_home-name.md"
NAME = "Rony Rodrigo Maximiliano Rodríguez-Ramírez"

STROKES = 31  # in name.pdf; a new export needs the numbers below redone
DROP = set()  # stray taps to leave out, if any
LINES = [range(0, 8), range(8, 17), range(17, 31)]  # Rony Rodrigo / Maximiliano / Rodríguez-Ramírez
TILT = [0.0, 0.0, 0.0]  # degrees each line rose to the right as written; rotated level (this one is level)
BREAKS = {2: "w", 7: "l", 16: "l", 23: "w", 24: "w"}  # pen lifts after: Rony, line 1, line 2, Rodríguez, hyphen

# Draw-in timing: a steady pen speed so the ink takes INK_MS in all, a floor for dots
# and accents, and pauses where the pen lifts (within a word, between words, lines).
# Each stroke also eases out in CSS (html/custom.scss). HOLD_AFTER is the stroke that
# ends the first word: the homepage intro holds the rest of the page until then.
INK_MS, FLOOR = 1300, 30
PAUSE = {None: 20, "w": 90, "l": 140}
HOLD_AFTER = 2  # Rony

XY = re.compile(r"(-?[\d.]+) (-?[\d.]+)")


def remap(d, fn, digits=2):
    return XY.sub(lambda m: "{:.{n}f} {:.{n}f}".format(*fn(float(m.group(1)), float(m.group(2))), n=digits), d)


def length(d):
    pts = sample(d)
    return sum(math.dist(a, b) for a, b in zip(pts, pts[1:]))


with tempfile.TemporaryDirectory() as tmp:
    svg = Path(tmp) / "raw.svg"
    subprocess.run(["pdftocairo", "-svg", str(HERE / "name.pdf"), str(svg)], check=True)
    S = strokes(svg)
    F = filled(svg)
assert len(S) == STROKES, f"expected {STROKES} strokes in name.pdf, got {len(S)}; redo the numbers above"

# The y of Rony: GoodNotes saved part of it as a filled outline in five pieces, and
# stroke 2 skips over them (a move from the top of the arm to the foot of the loop).
# Pieces 0-2 are the downstroke, top to bottom; 3 is the tail coming back up through
# the stem after the loop, and 4 the flick at its end. Trace each piece's centerline
# and join them in that order, so the y draws as one stroke.
SPLICE, DOWN, UP = 2, [0, 1, 2], [3, 4]
assert len(F) == 1 and len(F[0]) == 5, "expected one filled shape in 5 pieces (the y of Rony)"
d, _ = S[SPLICE]
head, tail = d[:d.index("M", 1)], d[d.index("M", 1) + 1:]

def chain(start, pieces):
    """Centerlines of the pieces, each turned to begin at the end nearest the pen."""
    out, pen = [], start
    for k in pieces:
        c = centerline(F[0][k])
        if math.dist(c[-1], pen) < math.dist(c[0], pen):
            c.reverse()
        out += c; pen = c[-1]
    return out

pt = lambda s: tuple(map(float, s))
down = chain(pt(XY.findall(head)[-1]), DOWN)
up = chain(pt(XY.findall(tail)[-1]), UP)
L = lambda pts: "".join(f"L{x:.2f} {y:.2f} " for x, y in pts)
d = head + L(down) + "L" + tail.rstrip() + " " + L(up).rstrip()
S[SPLICE] = (d, [pt(q) for q in XY.findall(d)])

# Level each line: rotate it about its own center, so letters keep their shape and slant.
ds = {}
for line, deg in zip(LINES, TILT):
    ids = [i for i in line if i not in DROP]
    P = [p for i in ids for p in S[i][1]]
    cx = (min(p[0] for p in P) + max(p[0] for p in P)) / 2
    cy = (min(p[1] for p in P) + max(p[1] for p in P)) / 2
    co, si = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    for i in ids:
        ds[i] = remap(S[i][0], lambda x, y: (cx + (x - cx) * co - (y - cy) * si, cy + (x - cx) * si + (y - cy) * co))

# Left-align the lines on their leftmost ink.
def left(line):
    return min(p[0] for i in line if i in ds for p in sample(ds[i]))

for line in LINES[1:]:
    dx = left(LINES[0]) - left(line)
    for i in line:
        if i in ds:
            ds[i] = remap(ds[i], lambda x, y: (x + dx, y))

# Crop to the ink and scale to 290 units wide.
pts = [p for d in ds.values() for p in sample(d)]
pad = 2.5
x0, y0 = min(p[0] for p in pts), min(p[1] for p in pts)
k = (290 - 2 * pad) / (max(p[0] for p in pts) - x0)
for i in ds:
    ds[i] = remap(ds[i], lambda x, y: ((x - x0) * k + pad, (y - y0) * k + pad), digits=1)
h = (max(p[1] for p in pts) - y0) * k + 2 * pad

speed = sum(length(d) for d in ds.values()) / INK_MS
t, rows = 0.0, []
for i in sorted(ds):
    dur = max(FLOOR, length(ds[i]) / speed)
    rows.append(f'<path pathLength="1" style="--t:{t:.0f}ms;--d:{dur:.0f}ms" d="{ds[i]}"/>')
    end = t + dur
    if i == HOLD_AFTER:
        hold = end
    t = end + PAUSE[BREAKS.get(i)]

OUT.write_text(
    "<!-- Generated by html/handwriting/build.py from name.pdf; edit those, not this. -->\n"
    "```{=html}\n"
    f'<div class="home-name" role="heading" aria-level="1" aria-label="{NAME}" data-hold="{hold:.0f}">'
    f'<svg viewBox="0 0 290 {h:.1f}" fill="none" stroke="currentColor" stroke-width="1.7" '
    f'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false">\n'
    + "\n".join(rows)
    + "\n</svg></div>\n```\n",
    encoding="utf-8",
)
print(f"{OUT.relative_to(HERE.parent.parent)}: {len(ds)} strokes, 290 x {h:.1f}, draw-in {end / 1000:.2f}s, page held {hold:.0f}ms")
