"""Draw a declarative editorial shot. Each generated scene binds to its own card."""
import math
from functools import lru_cache

from PIL import Image, ImageDraw, ImageFont

PALETTES = {
    "ink": ("#121f29", "#edf0da", "#ff916c", "#42545a"),
    "paper": ("#f3e9ce", "#242e2c", "#be4b32", "#d7cdb5"),
    "violet": ("#251e38", "#f9ead8", "#c7e69a", "#514663"),
}
MOTIONS = ("orbit", "wave", "ripple")


@lru_cache(maxsize=32)
def font(size):
    return ImageFont.load_default(size=size)


def wrap(ink, text, face, limit):
    rows = [""]
    for word in text.split():
        candidate = (rows[-1] + " " + word).strip()
        if rows[-1] and ink.textlength(candidate, font=face) > limit:
            rows.append("")
        for char in ((" " if rows[-1] else "") + word):
            if rows[-1] and ink.textlength(rows[-1] + char, font=face) > limit:
                rows.append("")
            rows[-1] += char
    return rows


def paint(frame, t, duration, card, index, count):
    w, h = frame.size
    bg, fg, accent, grid = PALETTES[card["palette"]]
    frame.paste(bg, (0, 0, w, h))
    pen = ImageDraw.Draw(frame)
    left = int(w*.095)
    pen.line((left, h*.12, w-left, h*.12), fill=grid, width=2)
    pen.text((left, h*.078), f"{index+1:02d}   /   {count:02d}", font=font(24), fill=fg)
    u = t / duration
    x, y = w*.5, h*.42
    scale = w * .33
    for j in range(12):
        k = j/11
        if card["motion"] == "orbit":
            points = []
            for a in range(121):
                angle = a * math.tau / 120
                dx = math.cos(angle)*scale*(.35+.65*k)
                dy = math.sin(angle)*scale*(.35+.65*k)*.43
                roll = .4*math.sin(u*math.tau*.7) + k*.8
                points.append((x+dx*math.cos(roll)-dy*math.sin(roll),
                               y+dx*math.sin(roll)+dy*math.cos(roll)))
        elif card["motion"] == "wave":
            points = [(left+i*(w-2*left)/100,
                       y+(k-.5)*scale*.68+math.sin(i/100*math.tau*1.25 + u*math.tau + k*2)*scale*.60)
                      for i in range(101)]
        else:
            radius = scale*(.07+.92*k)
            cx = x + math.sin(u*math.tau + k*1.8)*scale*.22*(1-k)
            cy = y + math.cos(u*math.tau + k)*scale*.18*(1-k)
            pen.ellipse((cx-radius,cy-radius,cx+radius,cy+radius), outline=accent if j%3==0 else fg, width=3)
            continue
        pen.line(points, fill=accent if j%3==0 else fg, width=4, joint="curve")
    size = round(w*.10)
    while True:
        f = font(size)
        rows = wrap(pen, card["title"], f, w-2*left)
        if len(rows) <= 3 or size <= 26:
            break
        size -= 3
    top = h*.656 + 15*max(0, 1-5*u)**2
    pen.multiline_text((left, top), "\n".join(rows), fill=fg, font=f, spacing=1)
