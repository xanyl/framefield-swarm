"""An animated atlas of closed curves. All geometry is generated here."""

from functools import lru_cache
from math import cos, pi, sin, sqrt
from random import Random

from PIL import Image, ImageDraw, ImageFont

TAU = 2 * pi
PAPER = (235, 233, 216)
INK = (31, 37, 32)
ACCENT = (190, 53, 32)
MUTED = (79, 84, 72)
PANEL = (27, 34, 30)
PANEL_SIZE = (644, 650)

FIGURES = [
    (
        ("Single", "cycle."),
        "A circle holds its shape",
        "through every rotation.",
        "Fundamental",
    ),
    (
        ("Phase", "drift."),
        "A second frequency bends",
        "the loop out of plane.",
        "Interference",
    ),
    (
        ("Harmonic", "lock."),
        "Two and three turns meet",
        "in one repeating knot.",
        "Resonance",
    ),
]


@lru_cache(None)
def font(size):
    return ImageFont.load_default(size=size)


def lettering(draw, at, words, size, color=INK, tracking=0):
    x, y = at
    for ch in words:
        draw.text((x, y), ch, font=font(size), fill=color, anchor="lt")
        x += font(size).getlength(ch) + tracking


@lru_cache(None)
def stock():
    bg = Image.new("RGB", (720, 1280), PAPER)
    d = ImageDraw.Draw(bg)
    rng = Random(1532)
    for _ in range(24000):
        x, y = rng.randrange(bg.width), rng.randrange(bg.height)
        tint = rng.choice((-6, -4, 3))
        d.point((x, y), tuple(c + tint for c in PAPER))
    return bg


def center(u, figure, t):
    if figure == 0:
        return cos(u), sin(u), 0
    if figure == 1:
        delta = 0.4 * sin(1.1 * t)
        radius = 0.97 + 0.28 * cos(2 * u + delta)
        return radius * cos(u), radius * sin(u), 0.50 * sin(2 * u - delta)
    radius = 0.66 + 0.29 * cos(3 * u)
    return radius * cos(2 * u), radius * sin(2 * u), 0.46 * sin(3 * u)


def unit(v):
    n = sqrt(sum(q * q for q in v))
    return tuple(q / n for q in v)


def cross(a, b):
    return (
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    )


def sculpture(figure, t):
    # Two-times sampling smooths the thin etched contours in the print.
    ss = 2
    w, h = PANEL_SIZE
    art = Image.new("RGB", (w * ss, h * ss), PANEL)
    d = ImageDraw.Draw(art)

    def gridline(a, b, color):
        d.line(tuple(round(v * ss) for v in (*a, *b)), fill=color, width=ss)

    for x in range(36, w, 40):
        for y in range(31, h, 40):
            gridline((x - 1, y), (x + 1, y), (59, 65, 54))
    for x, y, dx, dy in (
        (21, 21, 1, 1),
        (w - 21, 21, -1, 1),
        (21, h - 21, 1, -1),
        (w - 21, h - 21, -1, -1),
    ):
        gridline((x, y), (x + 9 * dx, y), (126, 138, 115))
        gridline((x, y), (x, y + 9 * dy), (126, 138, 115))

    ax = (0.82, 0.68, 0.36)[figure] + 0.13 * sin(t * 0.9)
    ay = (0.25, 0.39, -0.10)[figure] + 0.20 * sin(0.7 * t + figure)
    az = (-0.46, -0.44, -0.50)[figure] + t * (0.19 if figure < 2 else 0.24)
    ca, sa, cb, sb, cc, sc = cos(ax), sin(ax), cos(ay), sin(ay), cos(az), sin(az)

    def rotate(x, y, z):
        y, z = y * ca - z * sa, y * sa + z * ca
        x, z = x * cb + z * sb, -x * sb + z * cb
        return x * cc - y * sc, x * sc + y * cc, z

    loops, sides = 96, 20
    tuber = (0.30, 0.20, 0.15)[figure]
    scale = (196, 192, 234)[figure]
    points, normals = [], []
    for k in range(loops):
        u = TAU * k / loops
        c = center(u, figure, t)
        c2 = center(u + 0.0005, figure, t)
        tangent = unit(tuple(b - a for a, b in zip(c, c2)))
        radial = unit(cross(tangent, (0, 0, 1)))
        up = cross(radial, tangent)
        row, light = [], []
        for j in range(sides):
            v = TAU * j / sides
            n = tuple(r * cos(v) + s * sin(v) for r, s in zip(radial, up))
            x, y, z = rotate(*(a + tuber * b for a, b in zip(c, n)))
            row.append(
                ((round(ss * (w / 2 + x * scale)), round(ss * (h / 2 - y * scale))), z)
            )
            light.append(rotate(*n))
        points.append(row)
        normals.append(light)

    faces = []
    for k, row in enumerate(points):
        kn = (k + 1) % loops
        for j, (xy, z) in enumerate(row):
            jn = (j + 1) % sides
            verts = (row[j], row[jn], points[kn][jn], points[kn][j])
            depth = sum(q[1] for q in verts)
            nx, ny, nz = normals[k][j]
            shine = max(0, min(1, 0.41 - 0.27 * nx + 0.45 * ny + 0.40 * nz))
            color = (int(117 + 127 * shine), int(44 + 96 * shine), int(31 + 52 * shine))
            faces.append((depth, k, j, [q[0] for q in verts], color))
    for _, k, j, p, color in sorted(faces, key=lambda f: f[0]):
        d.polygon(p, fill=color)
        if k % 2 == 0:
            # Dark meridians mark equal steps around the curve.
            d.line((p[0], p[1]), fill=(88, 50, 35), width=ss * 2)
        if j in (1, 10):
            d.line((p[0], p[3]), fill=(250, 201, 129), width=ss)
    return art.resize((w, h), Image.Resampling.LANCZOS)


def draw_shot(frame, figure, t, duration):
    frame.paste(stock())
    d = ImageDraw.Draw(frame)
    titles, sentence1, sentence2, caption = FIGURES[figure]
    for i, height in enumerate((12, 24, 34, 18)):
        d.rectangle(
            (41 + i * 8, 59 + (34 - height) // 2, 45 + i * 8, 59 + (34 + height) // 2),
            fill=ACCENT,
        )
    lettering(d, (90, 65), "PHASE STUDY", 22, INK, 2)
    lettering(d, (470, 69), "MOTION ATLAS   /   01", 16, MUTED, 1)
    d.line((38, 121, 682, 121), fill=INK, width=2)
    lettering(
        d, (41, 167), f"FIG. 0{figure + 1}    /    {caption.upper()}", 19, ACCENT, 2
    )
    title = " ".join(titles)
    size = 94 if figure == 2 else 108
    d.text((33, 222), title, font=font(size), fill=INK, anchor="lt", stroke_width=1)
    frame.paste(sculpture(figure, t), (38, 346))
    d.line((41, 1040, 77, 1040), fill=ACCENT, width=4)
    d.text((40, 1071), sentence1, font=font(32), fill=INK, anchor="lt")
    d.text((40, 1114), sentence2, font=font(32), fill=INK, anchor="lt")
    d.line((38, 1190, 682, 1190), fill=INK, width=2)
    for i in range(3):
        d.rectangle(
            (41 + i * 39, 1230, 70 + i * 39, 1234),
            fill=ACCENT if i == figure else (166, 168, 149),
        )
    lettering(d, (466, 1224), f"PLATE   0{figure + 1}    /    03", 17, MUTED, 1)
