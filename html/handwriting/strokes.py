"""Read GoodNotes strokes from a pdftocairo SVG: bake each path's matrix into its points.

strokes(path) -> list of (d, pts) in export (drawing) order, where d uses M/L/C with
absolute coordinates and pts holds every coordinate pair of d.
sample(d) -> points along the path, each cubic sampled at 8 steps.
"""
import math
import re


def strokes(path):
    svg = open(path).read()
    out = []
    for m in re.finditer(r'<path [^>]*stroke="rgb[^>]*>', svg):
        tag = m.group(0)
        d = re.search(r' d="([^"]*)"', tag).group(1)
        a, b, c, dd, e, f = map(float, re.search(r'matrix\(([^)]*)\)', tag).group(1).split(','))
        res, pts, nums = [], [], []
        for t in d.split():
            if t.isalpha():
                res.append(t)
                continue
            nums.append(float(t))
            if len(nums) == 2:
                u, v = nums
                x, y = a * u + c * v + e, b * u + dd * v + f
                pts.append((x, y)); res.append(f"{x:.2f} {y:.2f}"); nums = []
        out.append((" ".join(res).replace(" C ", "C").replace(" L ", "L").replace("M ", "M"), pts))
    return out


def filled(path):
    """Black filled shapes (GoodNotes sometimes saves part of a stroke as a filled outline
    instead of a pen line). Returns, per shape, a list of its closed pieces, each a list
    of points along the piece's outline."""
    svg = open(path).read()
    out = []
    for m in re.finditer(r'<path [^>]*fill="rgb\(0%, 0%, 0%\)"[^>]*>', svg):
        d = re.search(r' d="([^"]*)"', m.group(0)).group(1)
        assert "transform" not in m.group(0), "filled shape with a transform: handle it"
        d = re.sub(r"\s*Z\s*", " ", d).replace(" C ", "C").replace(" L ", "L").replace("M ", "M")
        out.append([sample(sub) for sub in re.split(r"(?=M)", d) if len(sub.split()) > 2])
    return out


def centerline(outline, n=10):
    """Centerline of a thin closed outline (one piece of a stroke saved as a shape): split
    the outline at its two farthest-apart points (the piece's ends) and average the two
    sides, matched by distance along each. Returns n points from one end to the other."""
    pts = outline[:-1] if outline[0] == outline[-1] else outline
    i, j = max(((a, b) for a in range(len(pts)) for b in range(a + 1, len(pts))),
               key=lambda ab: math.dist(pts[ab[0]], pts[ab[1]]))
    side1 = pts[i:j + 1]
    side2 = (pts[j:] + pts[:i + 1])[::-1]

    def at(chain, f):  # point a fraction f of the way along a polyline
        seg = [math.dist(a, b) for a, b in zip(chain, chain[1:])]
        goal, run = f * sum(seg), 0.0
        for (a, b), s in zip(zip(chain, chain[1:]), seg):
            if run + s >= goal and s > 0:
                t = (goal - run) / s
                return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)
            run += s
        return chain[-1]

    return [tuple((p + q) / 2 for p, q in zip(at(side1, k / (n - 1)), at(side2, k / (n - 1)))) for k in range(n)]


def sample(d):
    toks = re.findall(r"[MLC]|-?[\d.]+", d)
    i, cur, out = 0, None, []
    while i < len(toks):
        cmd = toks[i]; i += 1
        if cmd in "ML":
            cur = (float(toks[i]), float(toks[i + 1])); out.append(cur); i += 2
        else:
            p = [cur] + [(float(toks[i + k]), float(toks[i + k + 1])) for k in (0, 2, 4)]; i += 6
            for n in range(1, 9):
                s = n / 8; u = 1 - s
                out.append(tuple(u**3 * p[0][j] + 3 * u * u * s * p[1][j] + 3 * u * s * s * p[2][j] + s**3 * p[3][j] for j in (0, 1)))
            cur = p[3]
    return out
