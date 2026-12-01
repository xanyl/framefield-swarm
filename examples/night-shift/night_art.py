"""Three shots of a moth lighting a reading lamp, drawn as a cut-paper nocturne."""

from functools import lru_cache
from math import cos, pi, sin
from random import Random

from PIL import Image, ImageDraw, ImageFont

W, H = 720, 1280
INK = (36, 39, 52)
WALL = (39, 54, 65)
CREAM = (249, 228, 180)
BRASS = (219, 163, 97)
CORAL = (211, 111, 83)
TAU = 2 * pi


@lru_cache(None)
def font(size):
    return ImageFont.load_default(size=size)


def bezier(a, b, c, d, steps=18):
    points = []
    for i in range(steps + 1):
        t = i / steps
        s = 1 - t
        points.append(
            (
                s**3 * a[0] + 3 * s * s * t * b[0] + 3 * s * t * t * c[0] + t**3 * d[0],
                s**3 * a[1] + 3 * s * s * t * b[1] + 3 * s * t * t * c[1] + t**3 * d[1],
            )
        )
    return points


def curve(d, a, b, c, e, color, width=3):
    d.line(bezier(a, b, c, e), fill=color, width=width, joint="curve")


def ease(x):
    u = max(0.0, min(x, 1.0))
    return u * u * (3 - 2 * u)


def blend(a, b, n):
    return tuple(round(x + (y - x) * n) for x, y in zip(a, b))


def oval(d, x, y, rx, ry, color, outline=None, width=1):
    d.ellipse(
        (x - rx, y - ry, x + rx, y + ry), fill=color, outline=outline, width=width
    )


def star(d, x, y, r, color):
    d.polygon(
        [
            (x, y - r),
            (x + 0.22 * r, y - 0.20 * r),
            (x + r, y),
            (x + 0.22 * r, y + 0.20 * r),
            (x, y + r),
            (x - 0.22 * r, y + 0.20 * r),
            (x - r, y),
            (x - 0.22 * r, y - 0.20 * r),
        ],
        fill=color,
    )


@lru_cache(None)
def background():
    layer = Image.new("RGB", (W, H), WALL)
    d = ImageDraw.Draw(layer)
    # The old window is an arch clipped by a straight sill.
    d.rounded_rectangle(
        (56, 178, 408, 829), radius=174, fill=(64, 81, 84), outline=INK, width=6
    )
    d.rectangle((56, 434, 408, 821), fill=(64, 81, 84), outline=INK, width=6)
    d.rounded_rectangle((75, 198, 389, 797), radius=154, fill=(27, 39, 57))
    d.rectangle((75, 433, 389, 803), fill=(27, 39, 57))
    # The moon is print registration against the blue-black sky.
    oval(d, 193, 347, 46, 46, (239, 207, 148))
    oval(d, 215, 332, 44, 45, (27, 39, 57))
    rng = Random(38)
    for i in range(48):
        x, y = rng.randint(85, 380), rng.randint(240, 736)
        if (x - 225) ** 2 + (y - 347) ** 2 > 145**2 and y < 347:
            continue
        if (x - 194) ** 2 + (y - 345) ** 2 < 60**2:
            continue
        size = rng.choice((1, 2, 2, 3))
        oval(d, x, y, size, size, (157, 169, 162))
    for x, y, r in ((286, 305, 8), (127, 494, 7), (334, 543, 9), (263, 646, 5)):
        star(d, x, y, r, (221, 201, 159))
    for x, top, w in (
        (75, 705, 45),
        (118, 671, 40),
        (154, 719, 49),
        (201, 664, 60),
        (259, 705, 58),
        (313, 653, 59),
        (366, 714, 23),
    ):
        d.rectangle((x, top, x + w, 804), fill=(39, 53, 66))
        for wy in range(top + 17, 790, 32):
            for wx in range(x + 8, x + w - 5, 17):
                if rng.randrange(5) == 0:
                    d.rectangle((wx, wy, wx + 5, wy + 7), fill=(153, 132, 99))
    d.rectangle((75, 550, 389, 558), fill=(57, 71, 77))
    d.rectangle((232, 206, 239, 807), fill=(57, 71, 77))
    d.rounded_rectangle(
        (41, 804, 423, 828), radius=6, fill=(78, 86, 80), outline=INK, width=5
    )
    d.line((54, 815, 411, 815), fill=(124, 126, 103), width=2)
    # Woodcut lines follow the grain of the wall and the table.
    for _ in range(170):
        x, y = rng.randrange(W), rng.randrange(173, 1020)
        if 44 < x < 420 and 174 < y < 833:
            continue
        d.line((x, y, x + rng.randrange(2, 11), y - 1), fill=(46, 61, 70), width=1)
    d.polygon([(0, 1047), (720, 999), (720, 1280), (0, 1280)], fill=(65, 66, 69))
    d.line((0, 1047, 720, 999), fill=(124, 108, 91), width=4)
    d.polygon([(0, 1156), (720, 1092), (720, 1280), (0, 1280)], fill=(48, 53, 61))
    d.line((0, 1155, 720, 1091), fill=INK, width=6)
    for _ in range(50):
        x, y = rng.randrange(W), rng.randrange(1047, 1146)
        d.line((x, y, x + rng.randrange(10, 57), y - 2), fill=(79, 76, 75), width=1)
    # Two books make a perch on the left.
    for x, y, w, h, c in (
        (55, 1002, 230, 45, (143, 91, 79)),
        (74, 971, 185, 39, (110, 140, 131)),
    ):
        d.rounded_rectangle(
            (x, y, x + w, y + h), radius=9, fill=c, outline=INK, width=4
        )
        d.rounded_rectangle(
            (x + 13, y + 7, x + w - 5, y + h - 7), radius=3, fill=(193, 175, 140)
        )
        d.rectangle((x + 9, y + 3, x + 20, y + h - 3), fill=c)
        d.line(
            (x + 28, y + h * 0.58, x + w - 14, y + h * 0.58),
            fill=(142, 133, 115),
            width=1,
        )
    return layer


@lru_cache(None)
def grain():
    # Deterministic two-tone paper flecks applied after the camera move.
    rng = Random(114)
    texture = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(texture)
    for _ in range(16400):
        x, y = rng.randrange(W), rng.randrange(H)
        color = (
            (*CREAM, rng.randrange(14, 30))
            if rng.randrange(2)
            else (*INK, rng.randrange(20, 40))
        )
        d.line((x, y, x + rng.choice((0, 1, 1, 2)), y), fill=color)
    return texture


def glow(frame, brightness):
    if brightness <= 0:
        return
    light = Image.new("RGBA", frame.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(light)
    for i in range(28):
        # Nested translucent shapes grade from a soft penumbra toward the bulb.
        k = i / 27
        a = (246, 182, 108, round(brightness * (9 + 30 * k)))
        d.polygon(
            [
                (349 + 25 * k, 634),
                (602 - 30 * k, 622),
                (689 - 45 * k, 1023),
                (165 + 77 * k, 1063),
            ],
            fill=a,
        )
    oval(d, 445, 1027, 238, 18, (254, 198, 111, round(32 * brightness)))
    frame.paste(light, (0, 0), light)


def lamp(d, brightness, drop):
    # Cast-iron reading lamp with adjustable brass neck and pull switch.
    oval(d, 531, 1023, 106, 16, (42, 45, 52))
    d.rounded_rectangle(
        (445, 990, 617, 1021), radius=14, fill=(153, 76, 69), outline=INK, width=5
    )
    oval(d, 531, 993, 82, 17, CORAL, INK, 4)
    oval(d, 531, 989, 51, 7, (231, 142, 103))
    d.rounded_rectangle(
        (518, 672, 541, 992), radius=8, fill=BRASS, outline=INK, width=5
    )
    d.line((525, 700, 525, 973), fill=(246, 194, 124), width=3)
    curve(d, (530, 693), (532, 629), (601, 537), (535, 492), INK, 26)
    curve(d, (530, 693), (532, 629), (601, 537), (535, 492), BRASS, 15)
    oval(d, 530, 692, 20, 20, CORAL, INK, 4)
    oval(d, 530, 692, 7, 7, (248, 188, 124))
    # Shade silhouette and ink hatching.
    rim = bezier((319, 616), (349, 566), (406, 483), (500, 472))
    rim += bezier((500, 472), (550, 459), (572, 522), (632, 607))[1:]
    rim += bezier((632, 607), (603, 655), (374, 675), (319, 616))[1:]
    d.polygon(rim, fill=(203, 119, 83), outline=INK, width=5)
    for i in range(6):
        curve(
            d,
            (463 + 11 * i, 482),
            (437 + 13 * i, 510),
            (384 + 28 * i, 556),
            (353 + 43 * i, 612),
            (225, 149, 100),
            2,
        )
    d.ellipse(
        (318, 585, 633, 654),
        fill=blend((106, 82, 73), (255, 215, 144), brightness),
        outline=INK,
        width=5,
    )
    d.arc(
        (341, 594, 606, 643),
        4,
        167,
        fill=blend((146, 108, 86), (255, 241, 185), brightness),
        width=3,
    )
    oval(
        d, 474, 613, 29, 19, blend((154, 137, 108), (255, 245, 194), brightness), INK, 3
    )
    # The final three beads form a handle, large enough to register vertically.
    for y in range(647, int(762 + drop), 11):
        d.line((395, y, 395, y + 11), fill=(101, 87, 77), width=3)
        oval(d, 395, y, 3, 4, (230, 184, 122))
    oval(d, 395, 766 + drop, 9, 13, BRASS, INK, 3)


def moth(d, x, y, scale, flap, light, rest):
    # Rear and forewings rotate at the thorax. Antennae and feet have a delayed beat.
    fore = blend((187, 155, 135), (243, 179, 129), light)
    pale = blend((220, 204, 169), (255, 225, 160), light)

    def p(pt):
        return x + pt[0] * scale, y + pt[1] * scale

    def path(items, color, edge=INK, width=3):
        points = [p(z) for z in items]
        d.polygon(points, fill=color)
        if edge:
            d.line(
                points + [points[0]],
                fill=edge,
                width=max(1, round(width * scale)),
                joint="curve",
            )

    def line(a, b, c, e, color, width):
        d.line(
            [p(v) for v in bezier(a, b, c, e)],
            fill=color,
            width=max(1, round(width * scale)),
            joint="curve",
        )

    def dot(cx, cy, rx, ry, col, edge=None, ww=1):
        oval(
            d,
            *p((cx, cy)),
            rx * scale,
            ry * scale,
            col,
            edge,
            max(1, round(ww * scale)),
        )

    spread = 0.66 + 0.25 * flap + 0.16 * rest

    def top(z):
        return (z[0], z[1] * spread)

    # Rear wing with deep teal eyespot.
    lower = bezier((6, -5), (-30, -10), (-102, -18), (-110, 15))
    lower += bezier((-110, 15), (-99, 43), (-77, 58), (-61, 51))[1:]
    lower += bezier((-61, 51), (-27, 51), (-5, 20), (6, -5))[1:]
    path(lower, (153, 165, 144))
    dot(-76, 24, 10, 9, (74, 85, 82))
    dot(-76, 24, 4, 4, pale)
    wing = bezier((8, -6), (-4, -41), (-78, -110), (-113, -109))
    wing += bezier((-113, -109), (-128, -67), (-109, -20), (-78, 3))[1:]
    wing += bezier((-78, 3), (-48, 12), (-11, 9), (8, -6))[1:]
    path([top(z) for z in wing], fore)
    for a, b, c, e in (
        ((-110, -92), (-97, -63), (-48, -27), (5, -7)),
        ((-111, -75), (-100, -42), (-80, -22), (-55, -9)),
        ((-105, -45), (-85, -28), (-66, -14), (-48, -6)),
    ):
        line(top(a), top(b), top(c), top(e), (125, 99, 90), 2)
    ox, oy = top((-77, -52))
    dot(ox, oy, 14, 13 * spread, (104, 102, 94))
    dot(ox, oy, 9, 8 * spread, pale)
    dot(ox + 1, oy, 4, 4 * spread, (72, 84, 82))
    for sx, sy, r in ((-94, -72, 4), (-100, -57, 3), (-95, -39, 3)):
        a, b = top((sx, sy))
        dot(a, b, r, r, pale)
    # Body, round face and tiny inked expression.
    for dx, dy, r in ((-34, 9, 8), (-24, 7, 11), (-14, 4, 13), (-3, 0, 15)):
        dot(dx, dy, r + 4, r, pale, INK, 2)
    dot(11, -6, 19, 20, pale, INK, 3)
    for dx, dy in ((-11, -14), (-5, -20), (0, -23), (5, -23)):
        path([(dx, dy + 9), (dx - 3, dy - 6), (dx + 9, dy + 4)], pale, edge=None)
    dot(18, -10, 4, 6, INK)
    dot(19, -12, 1.3, 1.6, (255, 244, 207))
    line((20, 0), (23, 2), (26, 1), (29, -2), INK, 2)
    for dx, dy in ((4, -3), (13, 0)):
        line(
            (10 + dx, -24), (10 + dx, -39), (27 + dx, -50), (31 + dx, -49 + dy), INK, 3
        )
        dot(31 + dx, -49 + dy, 3, 4, pale)
    for dx in (-8, 2, 11):
        line((dx, 12), (dx + 1, 21), (dx + 9, 27), (dx + 15, 23), INK, 2)


def movement(shot, t):
    g = t + 3 * shot
    if shot == 0:
        u = ease(t / 3)
        x = 58 + 260 * u
        y = 913 - 99 * u - 88 * sin(pi * u) + 8 * sin(TAU * 0.77 * g)
    elif shot == 1:
        u = ease(t / 1.5)
        x = 318 + 54 * u
        y = 814 - 61 * u + 7 * sin(TAU * 0.77 * g) * (1 - u)
        y += 39 * ease((t - 1.60) / 0.36) * (1 - ease((t - 2.03) / 0.52))
    else:
        u = ease(t / 2.42)
        x = 372 - 200 * u
        y = 753 + 188 * u - 100 * sin(pi * u)
    drop = 39 * ease((g - 4.60) / 0.36) * (1 - ease((g - 5.03) / 0.52))
    b = ease((g - 4.94) / 0.10) * (
        1 - 0.74 * ease((g - 5.09) / 0.08) * (1 - ease((g - 5.23) / 0.13))
    )
    zoom = 1 + 0.28 * ease((g - 2.0) / 1.75) * (1 - ease((g - 5.85) / 2.30))
    return x, y, drop, b, zoom


def draw_shot(frame, shot, t, duration):
    g = shot * 3 + t
    frame.paste(background())
    x, y, drop, b, zoom = movement(shot, t)
    glow(frame, b)
    d = ImageDraw.Draw(frame)
    lamp(d, b, drop)
    rest = ease((g - 8.13) / 0.48)
    flap = (1 - rest) * cos(TAU * 3.8 * g) + rest * 0.48
    moth(d, x, y, 0.88 if shot < 2 else 0.88 + 0.07 * rest, flap, b, rest)
    # Push in on the switch, then return to the quiet room.
    if zoom > 1.0001:
        cw, ch = W / zoom, H / zoom
        left = (W - cw) * 0.53
        top = (H - ch) * 0.63
        frame.paste(
            frame.resize(
                (W, H), Image.Resampling.BICUBIC, (left, top, left + cw, top + ch)
            )
        )
    d = ImageDraw.Draw(frame)
    # Fixed letterpress title and chapter caption keep the shot readable in portrait.
    d.line((47, 60, 82, 60), fill=CORAL, width=4)
    d.text((98, 50), "A NOCTURNE", font=font(21), fill=CREAM, anchor="lt")
    d.text(
        (44, 89), "Night shift", font=font(66), fill=CREAM, anchor="lt", stroke_width=1
    )
    d.line((48, 1175, 672, 1175), fill=(127, 128, 115), width=2)
    for i in range(3):
        oval(d, 55 + 23 * i, 1208, 5, 5, CORAL if i == shot else (110, 119, 114))
    label = ("THE ARRIVAL", "THE SWITCH", "AFTERGLOW")[shot]
    d.text((672, 1197), label, font=font(23), fill=CREAM, anchor="rt")
    frame.paste(grain(), (0, 0), grain())
