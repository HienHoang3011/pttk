"""Draw the demo product pictures. They are illustrations, not photographs."""

from __future__ import annotations

import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

SIZE, SCALE = 800, 2
S = SIZE * SCALE


def scene(top, bottom, painter):
    """Put a flat drawing on a soft studio background and add light from the upper left."""
    ramp = np.linspace(0, 1, S)[:, None, None]
    room = np.array(top) * (1 - ramp) + np.array(bottom) * ramp
    room = np.repeat(room, S, axis=1)
    x, y = np.meshgrid(np.linspace(0, 1, S), np.linspace(0, 1, S))
    glow = np.exp(-(((x - .32) / .5) ** 2 + ((y - .28) / .45) ** 2))[:, :, None]
    room = np.clip(room + glow * 12, 0, 255)
    image = Image.fromarray(room.astype("uint8")).convert("RGBA")

    layer = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    painter(ImageDraw.Draw(layer))
    alpha = layer.getchannel("A")
    tint = tuple(int(c * .42) for c in bottom)
    box = alpha.getbbox()
    contact = Image.new("L", (S, S), 0)
    width = (box[2] - box[0]) * .46
    middle = (box[0] + box[2]) / 2
    ImageDraw.Draw(contact).ellipse([middle - width, box[3] - S * .022, middle + width, box[3] + S * .022], fill=130)
    image.paste(tint, mask=contact.filter(ImageFilter.GaussianBlur(S * .012)))
    cast = ImageChops.offset(alpha, int(S * .022), int(S * .02)).filter(ImageFilter.GaussianBlur(S * .02))
    image.paste(tint, mask=cast.point(lambda v: int(v * .2)))

    pixels = np.asarray(layer).astype("float32")
    light = 1.09 - .2 * (x * .65 + y * .35)
    edge = np.asarray(alpha.filter(ImageFilter.GaussianBlur(S * .012))).astype("float32") / 255
    light = light * (.9 + .1 * edge)
    pixels[:, :, :3] = np.clip(pixels[:, :, :3] * light[:, :, None], 0, 255)
    image.alpha_composite(Image.fromarray(pixels.astype("uint8"), "RGBA"))
    return image.convert("RGB")


def p(*values):
    return [v * S for v in values]


def leaf(draw, x, y, angle, length, width, color, vein=None, splits=0):
    points, ca, sa = [], math.cos(angle), math.sin(angle)
    steps = 40
    for side in (1, -1):
        row = []
        for i in range(steps + 1):
            t = i / steps
            w = width * math.sin(math.pi * t ** .8) * side
            if splits and .25 < t < .9 and int(t * splits * 2) % 2:
                w *= .45
            row.append((x + (length * t * ca - w * sa), y + (length * t * sa + w * ca)))
        points += row if side == 1 else row[::-1]
    draw.polygon([(a * S, b * S) for a, b in points], fill=color)
    if vein:
        draw.line([(x * S, y * S), ((x + length * ca * .95) * S, (y + length * sa * .95) * S)], fill=vein, width=5)


def pot(draw, color=(196, 108, 76), y=.64):
    draw.polygon([(S * .36, S * y), (S * .64, S * y), (S * .6, S * .86), (S * .4, S * .86)], fill=color)
    dark = tuple(int(c * .85) for c in color)
    draw.rounded_rectangle(p(.345, y - .02, .655, y + .035), 14, fill=dark)


def monstera(d):
    for a, l in ((-2.6, .3), (-2.05, .38), (-1.57, .42), (-1.1, .38), (-.5, .3)):
        x, y = .5 + math.cos(a) * .12, .62 + math.sin(a) * .14
        d.line(p(.5, .64, x, y), fill=(70, 110, 60), width=12)
        leaf(d, x, y, a, l * .8, .1, (46, 122, 72), (120, 175, 120), splits=7)
    pot(d, (232, 228, 218))


def snake(d):
    for i, (x, h) in enumerate(((.42, .36), (.46, .46), (.5, .52), (.54, .44), (.58, .34))):
        d.polygon([(S * (x - .026), S * .64), (S * (x + (i - 2) * .035), S * (.64 - h)), (S * (x + .026), S * .64)],
                  fill=(58, 118, 76), outline=(214, 205, 110), width=8)
    pot(d)


def pothos(d):
    for k, (x0, bend) in enumerate(((.38, -.1), (.46, -.04), (.54, .05), (.62, .1))):
        for i in range(6):
            t = i / 6
            leaf(d, x0 + bend * t, .42 + t * .4, 1.57 + (.7 if i % 2 else -.7), .09, .035,
                 (110 + 15 * (i % 2), 165, 75), (205, 220, 130))
    d.polygon([(S * .35, S * .28), (S * .65, S * .28), (S * .6, S * .45), (S * .4, S * .45)], fill=(240, 236, 226))
    for x in (.37, .63):
        d.line(p(x, .28, .5, .02), fill=(150, 130, 100), width=8)


def lily(d):
    for a in (-2.7, -2.3, -1.9, -1.3, -.9, -.45):
        leaf(d, .5, .64, a, .3, .045, (40, 105, 62), (90, 150, 95))
    for x, h in ((.44, .42), (.55, .5)):
        d.line(p(.5, .64, x, .64 - h), fill=(100, 140, 80), width=8)
        leaf(d, x, .66 - h, -1.75, .14, .045, (250, 250, 246))
        d.rounded_rectangle(p(x - .008, .57 - h, x + .008, .64 - h), 8, fill=(226, 205, 120))
    pot(d, (92, 112, 130))


def book(color, accent, title, author):
    def draw(d):
        d.polygon([(S * .7, S * .16), (S * .74, S * .19), (S * .74, S * .85), (S * .7, S * .84)], fill=(236, 230, 215))
        d.rounded_rectangle(p(.27, .16, .7, .84), 12, fill=color)
        d.rectangle(p(.27, .16, .3, .84), fill=tuple(int(c * .8) for c in color))
        d.ellipse(p(.38, .44, .62, .68), fill=accent)
        d.rectangle(p(.34, .72, .66, .725), fill=accent)
        font = ImageFont.load_default(size=int(S * .05))
        for i, line in enumerate(title.split("\n")):
            d.text((S * .5, S * (.24 + i * .06)), line, font=font, fill=(255, 250, 240), anchor="mm")
        d.text((S * .5, S * .77), author, font=ImageFont.load_default(size=int(S * .026)), fill=(255, 250, 240), anchor="mm")
    return draw


def headphones(d):
    d.arc(p(.26, .2, .74, .76), 180, 360, fill=(48, 50, 56), width=56)
    for x in (.22, .66):
        d.rounded_rectangle(p(x, .46, x + .12, .74), 60, fill=(38, 40, 46))
        d.rounded_rectangle(p(x + .02, .5, x + .1, .7), 44, fill=(84, 88, 98))


def earbuds(d):
    d.rounded_rectangle(p(.3, .52, .7, .8), 90, fill=(245, 245, 247), outline=(205, 205, 210), width=5)
    d.line(p(.3, .62, .7, .62), fill=(205, 205, 210), width=5)
    for x in (.38, .56):
        d.ellipse(p(x - .035, .26, x + .075, .38), fill=(250, 250, 252), outline=(195, 195, 202), width=5)
        d.rounded_rectangle(p(x, .34, x + .038, .5), 26, fill=(250, 250, 252), outline=(195, 195, 202), width=5)


def charger(d):
    d.rounded_rectangle(p(.34, .38, .62, .7), 46, fill=(250, 250, 250), outline=(205, 205, 210), width=5)
    for x in (.42, .52):
        d.rectangle(p(x, .29, x + .022, .38), fill=(165, 165, 172))
    for y in (.5, .58):
        d.rounded_rectangle(p(.44, y, .52, y + .024), 18, fill=(70, 72, 80))
    d.arc(p(.48, .56, .86, .86), 180, 360, fill=(235, 235, 238), width=22)
    d.rounded_rectangle(p(.82, .7, .87, .8), 12, fill=(220, 220, 225))


def keyboard(d):
    d.rounded_rectangle(p(.12, .38, .88, .7), 30, fill=(52, 56, 66))
    for r in range(4):
        for c in range(13):
            color = (224, 122, 80) if (r, c) in ((0, 0), (2, 12)) else (228, 230, 236)
            x, y = .145 + c * .055, .41 + r * .062
            d.rounded_rectangle(p(x, y, x + .046, y + .05), 10, fill=color)
    d.rounded_rectangle(p(.3, .658, .68, .688), 8, fill=(228, 230, 236))


def desk(wood):
    def draw(d):
        dark = tuple(int(c * .8) for c in wood)
        d.rectangle(p(.12, .42, .88, .47), fill=wood)
        for x in (.15, .81):
            d.polygon([(S * x, S * .47), (S * (x + .04), S * .47), (S * (x + .03), S * .86), (S * (x + .01), S * .86)], fill=dark)
        d.rectangle(p(.56, .47, .8, .57), fill=dark)
        d.ellipse(p(.67, .51, .69, .53), fill=(235, 225, 205))
        d.rectangle(p(.24, .25, .45, .39), fill=(60, 64, 74))
        d.rectangle(p(.335, .39, .355, .42), fill=(60, 64, 74))
    return draw


def chair(d):
    d.rounded_rectangle(p(.34, .16, .64, .5), 60, fill=(86, 112, 132))
    d.rounded_rectangle(p(.3, .52, .7, .6), 30, fill=(70, 94, 112))
    for x1, x2 in ((.34, .28), (.66, .72), (.42, .4), (.58, .6)):
        d.line(p(x1, .6, x2, .87), fill=(176, 130, 84), width=24)


def shelf(d):
    wood, dark = (190, 142, 90), (150, 108, 64)
    d.rectangle(p(.26, .1, .74, .86), fill=dark)
    for y in (.13, .32, .51, .7):
        d.rectangle(p(.29, y, .71, y + .15), fill=(112, 80, 48))
    colors = ((190, 80, 70), (80, 120, 160), (230, 200, 120), (90, 140, 100), (235, 230, 220))
    for r, y in enumerate((.13, .32, .51)):
        for i in range(8):
            h = .1 + .03 * ((i * 7 + r) % 3) / 2
            d.rectangle(p(.3 + i * .034, y + .15 - h, .33 + i * .034, y + .15), fill=colors[(i + r) % 5])
    for y in (.1, .28, .47, .66, .85):
        d.rectangle(p(.26, y, .74, y + .03), fill=wood)


def drawers(d):
    d.rounded_rectangle(p(.24, .34, .76, .82), 16, fill=(238, 234, 226), outline=(196, 188, 174), width=6)
    for y in (.37, .52, .67):
        d.rounded_rectangle(p(.27, y, .73, y + .125), 10, fill=(250, 247, 241), outline=(200, 192, 178), width=5)
        d.rounded_rectangle(p(.46, y + .052, .54, y + .068), 10, fill=(184, 142, 92))
    for x in (.28, .68):
        d.rectangle(p(x, .82, x + .04, .87), fill=(184, 142, 92))


def stem(d, x1, y1, x2, y2, color=(84, 128, 74), width=10):
    d.line(p(x1, y1, x2, y2), fill=color, width=width)


def rubber(d):
    stem(d, .5, .64, .5, .16, (112, 86, 62), 18)
    for i in range(8):
        y, side = .6 - i * .055, 1 if i % 2 else -1
        leaf(d, .5, y, -1.57 + side * (1.05 - i * .07), .24 - i * .008, .062, (34, 84, 58) if i % 2 else (42, 98, 68), (104, 150, 108))
    pot(d, (222, 178, 96))


def zz(d):
    for k, (a, h) in enumerate(((-.62, .4), (-.34, .48), (-.08, .52), (.2, .49), (.5, .42))):
        for i in range(8):
            t = .18 + i * .11
            x, y = .5 + math.sin(a) * h * t, .64 - math.cos(a) * h * t
            for side in (1, -1):
                leaf(d, x, y, -1.57 + a + side * .95, .085, .022, (40, 112 + k * 6, 60), None)
        stem(d, .5, .64, .5 + math.sin(a) * h, .64 - math.cos(a) * h, (74, 130, 70), 9)
    pot(d, (64, 72, 82))


def fern(d):
    for k in range(13):
        a = -2.95 + k * .232
        length = .34 - abs(k - 6) * .006
        for i in range(17):
            t = i / 17
            x, y = .5 + math.cos(a) * length * t, .62 + math.sin(a) * length * t + .2 * t * t * abs(math.cos(a))
            for side in (1, -1):
                leaf(d, x, y, a + .5 * t + side * 1.2, .055 * (1 - t * .7), .011, (66 + k * 3 % 20, 146, 72))
    pot(d, (205, 120, 92))


def palm(d):
    for a, h in ((-.75, .42), (-.42, .5), (-.1, .54), (.22, .52), (.55, .46), (.85, .36)):
        x2, y2 = .5 + math.sin(a) * h, .64 - math.cos(a) * h
        stem(d, .5, .64, x2, y2, (104, 142, 78), 9)
        for i in range(9):
            t = .42 + i * .065
            x, y = .5 + (x2 - .5) * t, .64 + (y2 - .64) * t
            for side in (1, -1):
                leaf(d, x, y, -1.57 + a + side * .85, .15 * (1.25 - t * .6), .012, (62, 138, 78))
    pot(d, (236, 232, 222))


def orchid(d):
    for a in (-2.75, -2.3, -.85, -.4):
        leaf(d, .5, .65, a, .2, .045, (52, 112, 68), (96, 150, 98))
    d.line([(S * x, S * y) for x, y in ((.5, .64), (.47, .42), (.5, .26), (.6, .17), (.7, .18))], fill=(110, 140, 80), width=11, joint="curve")
    for x, y in ((.49, .33), (.56, .22), (.64, .18), (.71, .22)):
        for i in range(5):
            leaf(d, x, y, i * 1.2566 - 1.57, .062, .03, (252, 248, 250))
        d.ellipse(p(x - .014, y - .012, x + .014, y + .018), fill=(206, 84, 140))
    pot(d, (150, 170, 190))


def cactus(d):
    d.ellipse(p(.31, .34, .69, .7), fill=(74, 134, 84))
    for i in range(7):
        w = .19 * math.cos((i - 3) / 3.6)
        d.arc(p(.5 - abs(i - 3) * .06 - .004, .345, .5 + abs(i - 3) * .06 + .004, .695), 270 if i > 3 else 90, 90 if i > 3 else 270, fill=(52, 104, 64), width=9)
        for j in range(8):
            x, y = .5 + (i - 3) * .058 * math.sin(math.pi * (j + 1) / 9), .37 + j * .038
            for a in (-.8, 0, .8):
                d.line(p(x, y, x + math.sin(a) * .02, y - math.cos(a) * .022), fill=(240, 206, 110), width=5)
    pot(d, (214, 132, 98), .66)


def rosette(d):
    for ring, (n, r, c) in enumerate(((13, .24, (112, 152, 148)), (11, .19, (132, 172, 166)), (8, .135, (154, 192, 184)), (5, .08, (184, 212, 202)))):
        for i in range(n):
            a = i * 2 * math.pi / n + ring * .3
            leaf(d, .5, .5, a, r, .05 - ring * .006, c, (206, 168, 170))
    pot(d, (240, 236, 228), .66)


def aloe(d):
    for a, h in ((-.95, .3), (-.6, .4), (-.28, .48), (.02, .52), (.32, .47), (.64, .39), (.98, .29)):
        leaf(d, .5, .66, -1.57 + a, h, .034, (104, 158, 118), (168, 206, 170))
    pot(d, (86, 124, 148))


def trailing(shape, color, vein, potColor):
    def draw(d):
        for k, (x0, bend) in enumerate(((.37, -.13), (.43, -.06), (.5, .0), (.57, .06), (.63, .13))):
            d.line([(S * (x0 + bend * t), S * (.4 + t * .44)) for t in (0, .3, .6, 1)], fill=(120, 140, 90), width=6)
            for i in range(7 if k % 2 else 8):
                t = i / 7
                x, y = x0 + bend * t, .42 + t * .42
                if shape == "heart":
                    for side in (-.35, .35):
                        leaf(d, x, y, 1.57 + side + (.5 if i % 2 else -.5), .085, .036, color)
                else:
                    for side in (.5, 2.64):
                        leaf(d, x, y, side, .048, .022, color, vein)
        d.rounded_rectangle(p(.34, .27, .66, .44), 60, fill=potColor)
        for x in (.36, .64):
            d.line(p(x, .28, .5, .03), fill=(150, 130, 100), width=8)
    return draw


def cover(color, accent, title, author, motif, ink=(255, 250, 240)):
    def draw(d):
        d.polygon([(S * .7, S * .14), (S * .745, S * .172), (S * .745, S * .842), (S * .7, S * .84)], fill=(240, 235, 222))
        for i in range(4):
            d.line(p(.709 + i * .009, .15 + i * .006, .709 + i * .009, .84), fill=(214, 206, 188), width=3)
        d.rounded_rectangle(p(.25, .14, .7, .84), 12, fill=color)
        if motif == "waves":
            for i in range(6):
                y = .5 + i * .055
                d.line([(S * (.25 + t * .009), S * (y + .014 * math.sin(t * .6 + i))) for t in range(51)], fill=accent, width=15)
        elif motif == "peaks":
            d.polygon([(S * .25, S * .74), (S * .4, S * .44), (S * .52, S * .66), (S * .6, S * .54), (S * .7, S * .74)], fill=accent)
            d.ellipse(p(.54, .36, .63, .45), fill=ink)
        elif motif == "dots":
            for r in range(6):
                for c in range(8):
                    q = .006 + .0026 * ((r * c) % 5)
                    d.ellipse(p(.3 + c * .05 - q, .44 + r * .052 - q, .3 + c * .05 + q, .44 + r * .052 + q), fill=accent)
        elif motif == "moon":
            d.ellipse(p(.36, .42, .6, .66), fill=accent)
            d.ellipse(p(.42, .4, .64, .62), fill=color)
            for x, y in ((.32, .44), (.58, .68), (.63, .4), (.36, .7), (.52, .5)):
                d.ellipse(p(x, y, x + .012, y + .012), fill=accent)
        elif motif == "grid":
            for i in range(5):
                h = (.08, .15, .11, .2, .26)[i]
                d.rounded_rectangle(p(.32 + i * .066, .72 - h, .37 + i * .066, .72), 8, fill=accent)
        elif motif == "net":
            q = ((.34, .48), (.5, .43), (.62, .52), (.4, .63), (.56, .68), (.48, .55))
            for i, u in enumerate(q):
                for v in q[i + 1:]:
                    d.line(p(*u, *v), fill=accent, width=4)
            for x, y in q:
                d.ellipse(p(x - .018, y - .018, x + .018, y + .018), fill=ink)
        elif motif == "loaf":
            d.rounded_rectangle(p(.34, .5, .61, .68), 110, fill=accent)
            for i in range(3):
                d.line(p(.41 + i * .06, .53, .39 + i * .06, .6), fill=color, width=16)
        elif motif == "bowl":
            d.pieslice(p(.34, .42, .61, .72), 0, 180, fill=accent)
            for i in range(3):
                d.arc(p(.39 + i * .06, .44, .43 + i * .06, .55), 90, 270, fill=ink, width=9)
        elif motif == "window":
            d.rounded_rectangle(p(.35, .42, .6, .7), 16, fill=accent)
            d.line(p(.475, .42, .475, .7), fill=color, width=14)
            d.line(p(.35, .56, .6, .56), fill=color, width=14)
        else:
            for i in range(9):
                a = i * math.pi / 8
                d.line(p(.475, .72, .475 - math.cos(a) * .2, .72 - math.sin(a) * .2), fill=accent, width=13)
            d.pieslice(p(.385, .63, .565, .81), 180, 360, fill=accent)
        d.rectangle(p(.25, .14, .282, .84), fill=tuple(int(c * .82) for c in color))
        for i, line in enumerate(title.split("\n")):
            d.text((S * .49, S * (.225 + i * .06)), line, font=ImageFont.load_default(size=int(S * .05)), fill=ink, anchor="mm")
        d.text((S * .49, S * .79), author, font=ImageFont.load_default(size=int(S * .026)), fill=ink, anchor="mm")
    return draw


def speaker(d):
    d.rounded_rectangle(p(.28, .34, .72, .8), 170, fill=(38, 140, 138))
    d.rounded_rectangle(p(.31, .37, .69, .7), 140, fill=(28, 112, 112))
    for r in range(11):
        for c in range(13):
            d.ellipse(p(.335 + c * .026, .395 + r * .026, .345 + c * .026, .405 + r * .026), fill=(20, 86, 88))
    for i in range(3):
        d.ellipse(p(.43 + i * .055, .735, .455 + i * .055, .76), fill=(214, 240, 236))


def microphone(d):
    d.rounded_rectangle(p(.4, .18, .6, .56), 170, fill=(46, 48, 56))
    for i in range(9):
        d.line(p(.415, .24 + i * .02, .585, .24 + i * .02), fill=(96, 100, 112), width=6)
    d.rectangle(p(.4, .43, .6, .445), fill=(216, 92, 70))
    d.arc(p(.34, .3, .66, .66), 0, 180, fill=(120, 124, 134), width=22)
    d.rectangle(p(.49, .655, .51, .8), fill=(120, 124, 134))
    d.rounded_rectangle(p(.36, .79, .64, .83), 24, fill=(46, 48, 56))


def mouse(d):
    d.rounded_rectangle(p(.36, .26, .64, .8), 220, fill=(72, 76, 86))
    d.line(p(.5, .27, .5, .48), fill=(42, 44, 52), width=8)
    d.arc(p(.36, .3, .64, .62), 20, 160, fill=(42, 44, 52), width=7)
    d.rounded_rectangle(p(.48, .34, .52, .43), 30, fill=(226, 130, 84))


def monitor(d):
    d.rounded_rectangle(p(.12, .2, .88, .66), 22, fill=(34, 36, 42))
    d.rectangle(p(.135, .215, .865, .64), fill=(46, 92, 140))
    d.polygon([(S * .135, S * .64), (S * .135, S * .52), (S * .35, S * .34), (S * .54, S * .52), (S * .66, S * .42), (S * .865, S * .58), (S * .865, S * .64)], fill=(78, 148, 168))
    d.ellipse(p(.68, .26, .75, .33), fill=(248, 214, 140))
    d.polygon([(S * .46, S * .66), (S * .54, S * .66), (S * .56, S * .81), (S * .44, S * .81)], fill=(70, 74, 84))
    d.rounded_rectangle(p(.34, .8, .66, .83), 16, fill=(50, 52, 60))


def webcam(d):
    d.rounded_rectangle(p(.26, .34, .74, .56), 180, fill=(40, 42, 50))
    d.ellipse(p(.41, .36, .59, .54), fill=(20, 22, 28))
    d.ellipse(p(.44, .39, .56, .51), fill=(54, 84, 128))
    d.ellipse(p(.465, .41, .5, .445), fill=(190, 214, 240))
    d.ellipse(p(.66, .44, .676, .456), fill=(96, 220, 140))
    d.polygon([(S * .44, S * .56), (S * .56, S * .56), (S * .6, S * .76), (S * .4, S * .76)], fill=(66, 70, 80))
    d.rounded_rectangle(p(.34, .75, .66, .79), 16, fill=(40, 42, 50))


def hub(d):
    d.rounded_rectangle(p(.2, .46, .74, .62), 34, fill=(188, 194, 202))
    d.rounded_rectangle(p(.2, .56, .74, .64), 24, fill=(150, 157, 167))
    for i, w in enumerate((.07, .07, .04, .04, .08)):
        x = .24 + (0, .09, .18, .24, .3)[i]
        d.rounded_rectangle(p(x, .582, x + w, .612), 8, fill=(44, 48, 58))
    d.arc(p(.62, .3, .9, .58), 200, 400, fill=(120, 126, 136), width=22)
    d.rounded_rectangle(p(.58, .31, .66, .37), 10, fill=(150, 157, 167))


def powerbank(d):
    d.rounded_rectangle(p(.34, .2, .66, .82), 60, fill=(42, 58, 98))
    d.rounded_rectangle(p(.36, .22, .64, .8), 50, fill=(52, 72, 118))
    for i in range(4):
        d.ellipse(p(.43 + i * .04, .7, .446 + i * .04, .716), fill=(150, 232, 180) if i < 3 else (96, 112, 150))
    d.polygon([(S * x, S * y) for x, y in ((.52, .34), (.44, .5), (.49, .5), (.47, .62), (.56, .45), (.51, .45))], fill=(246, 206, 104))


def stand(d):
    d.ellipse(p(.34, .76, .66, .84), fill=(226, 228, 232))
    d.polygon([(S * .48, S * .8), (S * .52, S * .8), (S * .53, S * .5), (S * .47, S * .5)], fill=(206, 208, 214))
    d.rounded_rectangle(p(.37, .18, .63, .68), 60, fill=(36, 38, 46))
    d.rounded_rectangle(p(.383, .193, .617, .667), 48, fill=(238, 150, 112))
    d.ellipse(p(.43, .3, .57, .44), fill=(252, 222, 190))
    d.text((S * .5, S * .54), "9:41", font=ImageFont.load_default(size=int(S * .05)), fill=(255, 250, 244), anchor="mm")


def lamp(d):
    d.ellipse(p(.32, .78, .6, .85), fill=(40, 42, 50))
    d.line([(S * .46, S * .8), (S * .36, S * .5), (S * .58, S * .26)], fill=(62, 66, 76), width=24, joint="curve")
    d.ellipse(p(.34, .48, .38, .52), fill=(216, 168, 74))
    d.polygon([(S * .52, S * .24), (S * .64, S * .2), (S * .78, S * .38), (S * .56, S * .44)], fill=(40, 42, 50))
    d.polygon([(S * .56, S * .44), (S * .78, S * .38), (S * .775, S * .4), (S * .565, S * .46)], fill=(255, 232, 160))


def watch(d):
    d.rounded_rectangle(p(.4, .1, .6, .34), 50, fill=(42, 52, 80))
    d.rounded_rectangle(p(.4, .62, .6, .88), 50, fill=(42, 52, 80))
    d.rounded_rectangle(p(.33, .28, .67, .68), 120, fill=(70, 74, 86))
    d.rounded_rectangle(p(.35, .3, .65, .66), 100, fill=(18, 20, 28))
    d.arc(p(.41, .36, .59, .54), -90, 180, fill=(120, 226, 160), width=22)
    d.text((S * .5, S * .45), "72", font=ImageFont.load_default(size=int(S * .06)), fill=(255, 255, 255), anchor="mm")
    d.text((S * .5, S * .6), "10:24", font=ImageFont.load_default(size=int(S * .034)), fill=(180, 190, 210), anchor="mm")
    d.rounded_rectangle(p(.67, .42, .69, .5), 8, fill=(96, 100, 112))


def tablet(d):
    d.rounded_rectangle(p(.16, .24, .84, .74), 40, fill=(92, 96, 106))
    d.rounded_rectangle(p(.18, .26, .82, .72), 26, fill=(250, 244, 232))
    d.ellipse(p(.28, .34, .5, .62), fill=(238, 142, 108))
    d.polygon([(S * .42, S * .72), (S * .6, S * .42), (S * .78, S * .72)], fill=(70, 128, 130))
    d.line(p(.76, .82, .92, .34), fill=(236, 238, 242), width=26)


def sofa(d):
    d.rounded_rectangle(p(.14, .34, .86, .66), 70, fill=(92, 122, 92))
    for x in (.2, .505):
        d.rounded_rectangle(p(x, .38, x + .295, .58), 40, fill=(112, 144, 110))
        d.rounded_rectangle(p(x, .55, x + .295, .67), 34, fill=(126, 158, 122))
    for x in (.1, .8):
        d.rounded_rectangle(p(x, .44, x + .1, .74), 50, fill=(84, 112, 84))
    d.rectangle(p(.18, .67, .82, .74), fill=(78, 104, 78))
    for x in (.2, .76):
        d.polygon([(S * x, S * .74), (S * (x + .04), S * .74), (S * (x + .028), S * .83), (S * (x + .012), S * .83)], fill=(160, 116, 74))


def armchair(d):
    d.pieslice(p(.22, .2, .78, .86), 180, 360, fill=(190, 98, 72))
    d.rounded_rectangle(p(.22, .5, .78, .72), 60, fill=(176, 88, 64))
    d.rounded_rectangle(p(.31, .48, .69, .62), 60, fill=(212, 124, 96))
    for x in (.28, .68):
        d.polygon([(S * x, S * .72), (S * (x + .04), S * .72), (S * (x + .028), S * .84), (S * (x + .012), S * .84)], fill=(96, 66, 44))


def stool(d):
    for x1, x2 in ((.4, .33), (.6, .67), (.46, .44), (.54, .56)):
        d.line(p(x1, .34, x2, .85), fill=(196, 152, 100), width=26)
    d.line(p(.36, .66, .64, .66), fill=(180, 136, 86), width=18)
    d.ellipse(p(.32, .27, .68, .39), fill=(222, 182, 128))


def bench(d):
    for x in (.18, .78):
        d.rectangle(p(x, .5, x + .04, .83), fill=(190, 140, 82))
    d.rounded_rectangle(p(.12, .45, .88, .51), 14, fill=(224, 174, 108))
    d.rectangle(p(.2, .69, .8, .72), fill=(204, 154, 92))
    for x, c in ((.28, (90, 110, 140)), (.4, (190, 92, 76))):
        d.rounded_rectangle(p(x, .63, x + .09, .69), 26, fill=c)


def roundtable(d):
    d.polygon([(S * .47, S * .48), (S * .53, S * .48), (S * .55, S * .8), (S * .45, S * .8)], fill=(188, 142, 92))
    d.ellipse(p(.32, .77, .68, .84), fill=(176, 130, 82))
    d.ellipse(p(.12, .4, .88, .56), fill=(190, 146, 96))
    d.ellipse(p(.12, .38, .88, .535), fill=(226, 186, 134))
    d.ellipse(p(.45, .4, .55, .44), fill=(120, 160, 176))
    d.polygon([(S * .455, S * .42), (S * .545, S * .42), (S * .525, S * .3), (S * .475, S * .3)], fill=(136, 176, 190))
    for a in (-1.9, -1.57, -1.2):
        leaf(d, .5, .3, a, .14, .03, (84, 138, 84))


def walldesk(d):
    d.rectangle(p(.24, .16, .76, .5), fill=(228, 198, 152))
    d.rectangle(p(.27, .19, .73, .47), fill=(206, 172, 124))
    for i, c in enumerate(((86, 120, 150), (200, 96, 76), (236, 206, 130), (96, 140, 108))):
        d.rectangle(p(.3 + i * .034, .28, .33 + i * .034, .4), fill=c)
    d.rectangle(p(.28, .4, .72, .415), fill=(236, 212, 170))
    d.polygon([(S * .24, S * .5), (S * .76, S * .5), (S * .86, S * .62), (S * .14, S * .62)], fill=(238, 212, 168))
    d.rectangle(p(.14, .62, .86, .645), fill=(206, 172, 124))
    for x1, x2 in ((.26, .18), (.74, .82)):
        d.line(p(x1, .42, x2, .6), fill=(90, 90, 96), width=10)


def nightstand(d):
    for x in (.3, .66):
        d.rectangle(p(x, .74, x + .04, .86), fill=(176, 128, 80))
    d.rounded_rectangle(p(.27, .34, .73, .76), 16, fill=(214, 168, 114))
    d.rectangle(p(.31, .48, .69, .72), fill=(236, 210, 164))
    for i in range(20):
        d.line(p(.31 + i * .02, .48, .31 + i * .02, .72), fill=(204, 168, 118), width=4)
        if i < 13:
            d.line(p(.31, .48 + i * .02, .69, .48 + i * .02), fill=(204, 168, 118), width=4)
    d.rectangle(p(.31, .38, .69, .45), fill=(150, 108, 66))
    d.ellipse(p(.645, .585, .67, .61), fill=(120, 84, 52))


def coatrack(d):
    d.ellipse(p(.34, .8, .66, .86), fill=(108, 74, 48))
    d.rectangle(p(.487, .1, .513, .83), fill=(132, 92, 60))
    for y, w in ((.16, .13), (.28, .11)):
        for side in (1, -1):
            d.line([(S * .5, S * (y + .06)), (S * (.5 + side * w), S * y)], fill=(132, 92, 60), width=20)
            d.ellipse(p(.5 + side * w - .014, y - .014, .5 + side * w + .014, y + .014), fill=(150, 108, 72))
    d.polygon([(S * x, S * y) for x, y in ((.37, .17), (.44, .24), (.45, .58), (.28, .58), (.31, .24))], fill=(206, 158, 88))
    d.polygon([(S * x, S * y) for x, y in ((.61, .29), (.66, .36), (.67, .52), (.56, .52), (.57, .36))], fill=(84, 112, 140))


def wardrobe(d):
    d.rectangle(p(.26, .1, .74, .84), fill=(232, 228, 220))
    for x in (.28, .505):
        d.rectangle(p(x, .12, x + .215, .68), fill=(248, 246, 240), outline=(206, 200, 190), width=5)
    d.rectangle(p(.28, .7, .72, .82), fill=(248, 246, 240), outline=(206, 200, 190), width=5)
    for x in (.47, .52):
        d.rounded_rectangle(p(x, .36, x + .011, .46), 8, fill=(190, 146, 96))
    d.rounded_rectangle(p(.45, .752, .55, .764), 8, fill=(190, 146, 96))
    for x in (.28, .68):
        d.rectangle(p(x, .84, x + .04, .87), fill=(190, 146, 96))


def cabinet(d):
    d.rounded_rectangle(p(.1, .46, .9, .74), 14, fill=(124, 84, 56))
    for i, x in enumerate((.12, .378, .636)):
        d.rectangle(p(x, .48, x + .246, .72), fill=(146, 102, 70) if i != 1 else (96, 64, 42))
        for j in range(12):
            if i != 1:
                d.line(p(x + .01 + j * .02, .48, x + .01 + j * .02, .72), fill=(126, 86, 58), width=5)
    d.rectangle(p(.4, .6, .6, .61), fill=(150, 108, 74))
    for x in (.16, .8):
        d.polygon([(S * x, S * .74), (S * (x + .035), S * .74), (S * (x + .025), S * .83), (S * (x + .01), S * .83)], fill=(94, 62, 40))
    d.rectangle(p(.3, .24, .7, .43), fill=(34, 36, 42))
    d.rectangle(p(.46, .43, .54, .46), fill=(54, 56, 64))


MINT, SAND, SKY, ROSE, LILAC, BUTTER = ((232, 245, 236), (196, 224, 206)), ((251, 243, 230), (238, 220, 194)), \
    ((230, 241, 250), (194, 216, 236)), ((253, 236, 230), (244, 206, 194)), ((240, 236, 250), (214, 206, 238)), \
    ((255, 246, 214), (248, 226, 158))

PICTURES = {
    "monstera": (MINT, monstera), "snake-plant": (BUTTER, snake), "pothos": (SKY, pothos), "peace-lily": (ROSE, lily),
    "rubber": (SAND, rubber), "zz": (ROSE, zz), "fern": (SKY, fern), "palm": (BUTTER, palm), "orchid": (LILAC, orchid),
    "cactus": (SKY, cactus), "rosette": (ROSE, rosette), "aloe": (MINT, aloe),
    "philodendron": (SAND, trailing("heart", (92, 150, 82), None, (214, 132, 98))),
    "hearts": (LILAC, trailing("pair", (110, 140, 112), (198, 206, 190), (240, 236, 228))),
    "book-code": (SAND, book((38, 70, 83), (233, 196, 106), "Clean\nSystems", "M. Arden")),
    "book-novel": (SKY, book((158, 62, 62), (244, 200, 150), "The Quiet\nHarbour", "Lena Moss")),
    "book-garden": (ROSE, book((64, 110, 76), (200, 220, 150), "Balcony\nGardens", "Tran Mai")),
    "book-data-from-zero": (LILAC, cover((58, 52, 120), (246, 190, 90), "Data From\nZero", "Ines Calder", "grid")),
    "book-networks-explained": (MINT, cover((20, 92, 102), (120, 210, 200), "Networks\nExplained", "Oscar Lindt", "net")),
    "book-everyday-economics": (BUTTER, cover((206, 86, 58), (250, 214, 150), "Everyday\nEconomics", "Ravi Menon", "dots")),
    "book-night-train-north": (SKY, cover((24, 32, 66), (96, 124, 190), "Night Train\nNorth", "Elise Vann", "peaks")),
    "book-the-salt-road": (SAND, cover((196, 138, 70), (250, 224, 178), "The Salt\nRoad", "Amir Dane", "waves")),
    "book-mua-ha-tren-doi": (MINT, cover((74, 142, 104), (250, 226, 120), "Mua Ha\nTren Doi", "Nguyen Lam", "sun")),
    "book-letters-to-the-moon": (LILAC, cover((48, 50, 96), (250, 224, 150), "Letters to\nthe Moon", "Cora Finch", "moon")),
    "book-simple-bread": (ROSE, cover((244, 232, 210), (196, 130, 72), "Simple\nBread", "Paula Reyes", "loaf", (84, 54, 34))),
    "book-small-space-living": (SKY, cover((232, 236, 232), (110, 156, 140), "Small Space\nLiving", "Jun Arai", "window", (36, 60, 54))),
    "book-mon-ngon-moi-ngay": (BUTTER, cover((176, 50, 46), (250, 220, 170), "Mon Ngon\nMoi Ngay", "Le Thu", "bowl")),
    "headphones": (SKY, headphones), "earbuds": (MINT, earbuds), "charger": (SAND, charger), "keyboard": (ROSE, keyboard),
    "speaker": (BUTTER, speaker), "microphone": (LILAC, microphone), "mouse": (MINT, mouse), "monitor": (SAND, monitor),
    "webcam": (ROSE, webcam), "hub": (SKY, hub), "powerbank": (ROSE, powerbank), "stand": (MINT, stand),
    "lamp": (BUTTER, lamp), "watch": (ROSE, watch), "tablet": (LILAC, tablet),
    "desk-oak": (MINT, desk((204, 158, 104))), "desk-walnut": (ROSE, desk((122, 84, 58))), "chair": (SAND, chair),
    "bookshelf": (SKY, shelf), "drawers": (BUTTER, drawers), "sofa": (SAND, sofa), "armchair": (SKY, armchair),
    "stool": (MINT, stool), "bench": (LILAC, bench), "roundtable": (ROSE, roundtable), "walldesk": (SKY, walldesk),
    "nightstand": (MINT, nightstand), "coatrack": (SAND, coatrack), "wardrobe": (SKY, wardrobe), "cabinet": (BUTTER, cabinet)}


def drawAll(folder: str) -> None:
    Path(folder).mkdir(parents=True, exist_ok=True)
    for name, (background, painter) in PICTURES.items():
        path = Path(folder) / f"{name}.jpg"
        if not path.exists():
            scene(*background, painter).resize((SIZE, SIZE), Image.LANCZOS).save(path, quality=90)


if __name__ == "__main__":
    drawAll(str(Path(__file__).resolve().parent.parent / "data" / "images"))
