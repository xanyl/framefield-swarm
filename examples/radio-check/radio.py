"""A two-station shortwave play. All artwork is drawn from geometric primitives."""
from functools import lru_cache
import json
from math import cos, pi, sin
from pathlib import Path
from random import Random

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).parent
TAKES = json.loads((ROOT / "timings.json").read_text())["lines"]
CUES = json.loads((ROOT / "mouth.json").read_text())["mouthCues"]
W, H = 720, 1280
WHITE = "#fff1d6"
COAL = "#202d30"
MINT = "#acdbc4"
PEACH = "#ff9c77"
STATIONS = {
    "Beacon": ("#243d42", "#325258", MINT, "#efdba5", "01", "BEACON"),
    "Relay": ("#493345", "#604754", PEACH, "#eaa18a", "02", "RELAY"),
}


@lru_cache(None)
def font(size):
    return ImageFont.load_default(size=size)


@lru_cache(None)
def paper(role):
    bg, rule, signal, metal, no, name = STATIONS[role]
    img = Image.new("RGB", (W, H), bg)
    d = ImageDraw.Draw(img)
    rand = Random(24)
    for i in range(9000):
        x, y = rand.randrange(W), rand.randrange(H)
        d.point((x, y), fill=rule)
    # A field of radio-wave arcs centered on the antenna.
    for n in range(9):
        r = 80 + n*37
        d.arc((550-r, 395-r, 550+r, 395+r), 200, 319, fill=rule, width=2)
    d.line((48, 76, 672, 76), fill=signal, width=2)
    d.ellipse((48, 103, 62, 117), fill=signal)
    d.text((77, 96), "SHORTWAVE THEATRE", font=font(25), fill=WHITE)
    d.text((672, 96), "FM  /  07", font=font(25), anchor="ra", fill=signal)
    d.text((43, 140), "Radio check.", font=font(95), fill=WHITE)
    d.text((49, 273), "Two voices on the night frequency", font=font(27), fill=signal)
    d.line((48, 1160, 672, 1160), fill=rule, width=2)
    d.text((48, 1181), "ON AIR   /   STATION " + no, font=font(22), fill=signal)
    d.text((672, 1181), name, font=font(22), fill=WHITE, anchor="ra")
    return img


def mouth(d, x, y, shape):
    if shape in ("X", "A"):
        d.arc((x-30,y-14,x+30,y+7), 8, 171, fill=COAL, width=7)
        return
    widths = {"B":34,"C":32,"D":28,"E":20,"F":14,"G":29,"H":34}
    heights = {"B":11,"C":19,"D":27,"E":19,"F":14,"G":12,"H":17}
    a, b = widths[shape], heights[shape]
    d.ellipse((x-a, y-b, x+a, y+b), fill=COAL)
    if shape in ("B","C","G"):
        d.rounded_rectangle((x-a*.65, y-b*.67, x+a*.65, y-b*.15), 4, fill=WHITE)
    if shape in ("C","D","H"):
        d.arc((x-a*.63, y, x+a*.63, y+b*.93), 180, 348, fill=PEACH, width=7)


def draw_radio(frame, t, shot):
    role = TAKES[shot]["speaker"]
    bg, rule, signal, metal, no, name = STATIONS[role]
    frame.paste(paper(role))
    phase = 2*pi*t
    active = any(row["speaker"] == role and row["start"] <= t < row["end"] for row in TAKES)
    shape = next((c["value"] for c in CUES if c["start"] <= t < c["end"]), "X") if active else "X"
    # Draw the receiver on its own transparent plane so the entire rig can breathe.
    rig = Image.new("RGBA", (600, 635), (0,0,0,0))
    d = ImageDraw.Draw(rig)
    d.line((440, 240, 526, 44), fill=COAL, width=11)
    d.line((442, 238, 526, 44), fill=WHITE, width=5)
    d.ellipse((515, 32, 537, 54), fill=signal, outline=COAL, width=3)
    for i in range(3):
        r = 16 + 11*i + int(t*14)%11
        d.arc((525-r,43-r,525+r,43+r), 212, 300, fill=signal, width=2)
    # An inset carrying handle with two metal rivets.
    d.rounded_rectangle((154, 176, 419, 298), 47, fill=COAL)
    d.rounded_rectangle((179, 196, 394, 283), 33, fill=bg)
    d.line((196, 185, 369, 185), fill=signal, width=3)
    d.rounded_rectangle((42, 260, 555, 590), 45, fill="#17272b")
    d.rounded_rectangle((36, 242, 548, 571), 43, fill=metal, outline=COAL, width=6)
    d.rounded_rectangle((46, 252, 538, 560), 34, outline=WHITE, width=3)
    for cx, cy in [(66,273),(515,273),(66,540),(515,540)]:
        d.ellipse((cx-5,cy-5,cx+5,cy+5), fill=COAL)
        d.line((cx-2,cy+2,cx+2,cy-2), fill=WHITE, width=1)
    d.rounded_rectangle((78,284,386,504), 29, fill=COAL)
    d.rounded_rectangle((86,292,378,494), 21, fill="#8fb9a0" if role=="Beacon" else "#e7b99d")
    for i in range(13):
        d.line((100,306+i*14,365,306+i*14), fill="#86ab94" if role=="Beacon" else "#dcad91", width=1)
    z = (t + (0.3 if role=="Relay" else 0)) % 3.3
    blink = max(.12, min(1, abs(z-1.74)/.09))
    for ex in (170,293):
        ey = 365 + 2*sin(phase*.8)
        if role=="Beacon":
            d.rounded_rectangle((ex-11,ey-16*blink,ex+11,ey+16*blink), 8, fill=COAL)
        else:
            d.arc((ex-17,ey-13*blink,ex+17,ey+9*blink), 182, 358, fill=COAL, width=7)
        d.line((ex-18,ey-29,ex+9,ey-34+(6 if role=="Relay" else 0)), fill=COAL, width=4)
    mouth(d, 232, 438, shape)
    for idx, cy in enumerate((336,430)):
        radius = 33 if idx == 0 else 24
        d.ellipse((459-radius,cy-radius,459+radius,cy+radius), fill=COAL)
        d.ellipse((463-radius,cy-radius+4,459+radius-4,cy+radius-5), fill="#81908a" if idx==0 else bg)
        angle = -.9 + .12*sin(t*3)
        d.line((459,cy,459+cos(angle)*radius*.7,cy+sin(angle)*radius*.7), fill=WHITE, width=4)
    for i in range(8):
        d.rounded_rectangle((400+i*11,510,404+i*11,529), 2, fill=COAL)
    d.rounded_rectangle((92,567,154,580), 5, fill=COAL)
    d.rounded_rectangle((435,567,497,580), 5, fill=COAL)
    d.text((90,517), "FIELD RECEIVER    /    " + no, font=font(18), fill=COAL)
    tilt = (-2.4 if role=="Beacon" else 2.2) + .7*sin(t*2)
    rig = rig.rotate(tilt, resample=Image.Resampling.BICUBIC)
    where = (61, 346 + round(5*sin(t*2.4)))
    frame.paste(rig, where, rig)
    d = ImageDraw.Draw(frame)
    d.line((52, 977, 668, 977), fill=rule, width=2)
    # VU-style transmit meter. The active mouth drives its envelope.
    for i in range(42):
        height = 3 if not active else 5 + (5 if shape in ("X","A") else 24)*abs(sin(i*.30+phase*1.7)*cos(i*.1-phase))
        x = 58+i*14.7
        d.line((x,977-height,x,977+height), fill=signal, width=5)
