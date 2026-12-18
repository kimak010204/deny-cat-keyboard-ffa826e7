#!/usr/bin/env python3
"""Deny Everything: The Cat on the Keyboard.

One-frame editorial cartoon, drawn procedurally with the standard library
only. Writes a deterministic 1024x1024 PNG to $MAKEFUN_OUTPUT_DIR/entry.png
(falling back to /output/entry.png). Nothing is written into the repo.
"""
import math
import os
import struct
import zlib

W = H = 1024
SS = 2                      # supersample factor, box-downsampled for AA
SW, SH = W * SS, H * SS
buf = bytearray(SW * SH * 3)

INK = (43, 26, 18)


def C(hexstr):
    return tuple(int(hexstr[i:i + 2], 16) for i in (0, 2, 4))


def put(x, y, col):
    if 0 <= x < SW and 0 <= y < SH:
        i = (y * SW + x) * 3
        buf[i], buf[i + 1], buf[i + 2] = col


def span(y, x0, x1, col):
    if y < 0 or y >= SH:
        return
    x0 = max(0, int(x0)); x1 = min(SW - 1, int(x1))
    if x1 < x0:
        return
    i = (y * SW + x0) * 3
    n = x1 - x0 + 1
    buf[i:i + n * 3] = bytes(col) * n


def rect(x0, y0, x1, y1, col):
    for y in range(int(y0 * SS), int(y1 * SS) + 1):
        span(y, x0 * SS, x1 * SS, col)


def rrect(x0, y0, x1, y1, r, col):
    for yy in range(int(y0 * SS), int(y1 * SS) + 1):
        y = yy / SS
        dy = max(y0 + r - y, y - (y1 - r), 0.0)
        inset = r - math.sqrt(max(r * r - dy * dy, 0.0)) if dy else 0.0
        span(yy, (x0 + inset) * SS, (x1 - inset) * SS, col)


def ellipse(cx, cy, rx, ry, col):
    for yy in range(int((cy - ry) * SS), int((cy + ry) * SS) + 1):
        t = (yy / SS - cy) / ry
        if abs(t) > 1:
            continue
        dx = rx * math.sqrt(1 - t * t)
        span(yy, (cx - dx) * SS, (cx + dx) * SS, col)


def ellipse_ring(cx, cy, rx, ry, thick, col):
    ellipse(cx, cy, rx, ry, col)
    ellipse(cx, cy, rx - thick, ry - thick, col)  # placeholder overwritten by caller


def poly(pts, col):
    ys = [p[1] for p in pts]
    for yy in range(int(min(ys) * SS), int(max(ys) * SS) + 1):
        y = yy / SS
        xs = []
        for (ax, ay), (bx, by) in zip(pts, pts[1:] + pts[:1]):
            if (ay <= y < by) or (by <= y < ay):
                xs.append(ax + (y - ay) * (bx - ax) / (by - ay))
        xs.sort()
        for i in range(0, len(xs) - 1, 2):
            span(yy, xs[i] * SS, xs[i + 1] * SS, col)


def line(x0, y0, x1, y1, thick, col):
    r = thick / 2.0
    minx, maxx = min(x0, x1) - r, max(x0, x1) + r
    miny, maxy = min(y0, y1) - r, max(y0, y1) + r
    dx, dy = x1 - x0, y1 - y0
    L2 = dx * dx + dy * dy or 1.0
    for yy in range(int(miny * SS), int(maxy * SS) + 1):
        y = yy / SS
        for xx in range(int(minx * SS), int(maxx * SS) + 1):
            x = xx / SS
            t = max(0.0, min(1.0, ((x - x0) * dx + (y - y0) * dy) / L2))
            px, py = x0 + t * dx, y0 + t * dy
            if (x - px) ** 2 + (y - py) ** 2 <= r * r:
                put(xx, yy, col)


def curve(pts, thick, col):
    """Thick polyline through points (Catmull-Rom-ish via dense sampling)."""
    if len(pts) < 3:
        line(pts[0][0], pts[0][1], pts[1][0], pts[1][1], thick, col)
        return
    ext = [pts[0]] + list(pts) + [pts[-1]]
    prev = None
    for i in range(len(ext) - 3):
        p0, p1, p2, p3 = ext[i:i + 4]
        for s in range(25):
            t = s / 25.0
            x = 0.5 * ((2 * p1[0]) + (-p0[0] + p2[0]) * t +
                       (2 * p0[0] - 5 * p1[0] + 4 * p2[0] - p3[0]) * t * t +
                       (-p0[0] + 3 * p1[0] - 3 * p2[0] + p3[0]) * t ** 3)
            y = 0.5 * ((2 * p1[1]) + (-p0[1] + p2[1]) * t +
                       (2 * p0[1] - 5 * p1[1] + 4 * p2[1] - p3[1]) * t * t +
                       (-p0[1] + 3 * p1[1] - 3 * p2[1] + p3[1]) * t ** 3)
            if prev:
                line(prev[0], prev[1], x, y, thick, col)
            prev = (x, y)


def arc(cx, cy, rx, ry, a0, a1, thick, col):
    steps = max(24, int(abs(a1 - a0) * 40))
    prev = None
    for i in range(steps + 1):
        a = a0 + (a1 - a0) * i / steps
        p = (cx + rx * math.cos(a), cy + ry * math.sin(a))
        if prev:
            line(prev[0], prev[1], p[0], p[1], thick, col)
        prev = p


# ---- tiny 5x7 bitmap font for the typed gibberish -------------------------
FONT = {
    'a': "01110 10001 10001 11111 10001 10001 10001",
    'b': "11110 10001 10001 11110 10001 10001 11110",
    'c': "01110 10001 10000 10000 10000 10001 01110",
    'd': "11100 10010 10001 10001 10001 10010 11100",
    'e': "11111 10000 10000 11110 10000 10000 11111",
    'f': "11111 10000 10000 11110 10000 10000 10000",
    'g': "01110 10001 10000 10111 10001 10001 01111",
    'h': "10001 10001 10001 11111 10001 10001 10001",
    'i': "01110 00100 00100 00100 00100 00100 01110",
    'j': "00111 00010 00010 00010 00010 10010 01100",
    'k': "10001 10010 10100 11000 10100 10010 10001",
    'l': "10000 10000 10000 10000 10000 10000 11111",
    'm': "10001 11011 10101 10101 10001 10001 10001",
    'n': "10001 11001 10101 10011 10001 10001 10001",
    'o': "01110 10001 10001 10001 10001 10001 01110",
    'p': "11110 10001 10001 11110 10000 10000 10000",
    'q': "01110 10001 10001 10001 10101 10010 01101",
    'r': "11110 10001 10001 11110 10100 10010 10001",
    's': "01111 10000 10000 01110 00001 00001 11110",
    't': "11111 00100 00100 00100 00100 00100 00100",
    'u': "10001 10001 10001 10001 10001 10001 01110",
    'v': "10001 10001 10001 10001 10001 01010 00100",
    'w': "10001 10001 10001 10101 10101 11011 10001",
    'x': "10001 01010 00100 00100 00100 01010 10001",
    'y': "10001 10001 01010 00100 00100 00100 00100",
    'z': "11111 00001 00010 00100 01000 10000 11111",
    ';': "00000 01100 01100 00000 01100 01100 01000",
    ',': "00000 00000 00000 00000 01100 01100 01000",
    '.': "00000 00000 00000 00000 00000 01100 01100",
    '[': "00111 00100 00100 00100 00100 00100 00111",
    ']': "11100 00100 00100 00100 00100 00100 11100",
    '?': "01110 10001 00001 00010 00100 00000 00100",
    '!': "00100 00100 00100 00100 00100 00000 00100",
    '#': "01010 01010 11111 01010 11111 01010 01010",
    '@': "01110 10001 10111 10101 10110 10000 01110",
    '*': "00000 10101 01110 11111 01110 10101 00000",
    '=': "00000 00000 11111 00000 11111 00000 00000",
    '/': "00001 00010 00010 00100 01000 01000 10000",
    '-': "00000 00000 00000 11111 00000 00000 00000",
    ' ': "00000 00000 00000 00000 00000 00000 00000",
}


def text(s, x, y, px, col, glow=None):
    """Draw bitmap text; px = size of one font pixel."""
    for ch in s:
        glyph = FONT.get(ch.lower(), FONT['?']).split()
        for gy, row in enumerate(glyph):
            for gx, bit in enumerate(row):
                if bit == '1':
                    cx = x + gx * px + px / 2
                    cy = y + gy * px + px / 2
                    if glow:
                        ellipse(cx, cy, px * 0.95, px * 0.95, glow)
                    rrect(cx - px * 0.54, cy - px * 0.54,
                          cx + px * 0.54, cy + px * 0.54, px * 0.18, col)
        x += 6 * px
    return x


def draw():
    # ---- room / wall ------------------------------------------------------
    rect(0, 0, 1024, 1024, C("1d4a56"))
    ellipse(512, 430, 640, 520, C("25606f"))          # soft wall glow
    ellipse(512, 430, 470, 400, C("2b6a7a"))

    # ---- monitor ----------------------------------------------------------
    rrect(52, 36, 972, 600, 38, C("0e141b"))          # bezel
    rrect(52, 36, 972, 600, 38, INK)
    rrect(60, 44, 964, 592, 32, C("141e28"))
    rrect(84, 68, 940, 548, 20, C("0a2e3a"))          # screen
    rrect(84, 68, 940, 300, 20, C("0e3a49"))          # screen sheen band
    ellipse(512, 300, 430, 260, C("103f4f"))

    # gibberish the cat just typed: home-row mashing, huge and glowing
    lime, cyan, amber = C("9dff57"), C("4de8ff"), C("ffd23f")
    text("asdfghjkl;;;;;", 140, 80, 8.4, lime, glow=C("2a5c2e"))
    text("qwertyuiop[[[", 140, 146, 8.4, cyan, glow=C("1d4d5c"))
    text("zxcvbnm,,,,,,", 140, 212, 8.4, amber, glow=C("5c4a1d"))
    # one more mashed line peeking out beside the head, cursor still blinking
    text(";;;", 792, 470, 8.4, lime, glow=C("2a5c2e"))
    rrect(792 + 3 * 6 * 8.4, 470, 792 + 4 * 6 * 8.4 - 10, 470 + 7 * 8.4, 4, lime)

    # monitor neck + desk
    rect(462, 592, 562, 668, C("141e28"))
    rect(0, 652, 1024, 1024, C("7a3f22"))             # desk
    rect(0, 652, 1024, 690, C("93522c"))
    line(0, 690, 1024, 690, 5, C("5d2f18"))

    # ---- keyboard (foreground, perspective) -------------------------------
    kb_top, kb_bot = 716, 1008
    poly([(86, kb_top), (938, kb_top), (1002, kb_bot), (22, kb_bot)], INK)
    poly([(96, kb_top + 8), (928, kb_top + 8), (988, kb_bot - 10),
          (36, kb_bot - 10)], C("232a33"))
    rows = [(736, 38, 13), (784, 42, 13), (836, 46, 12), (892, 52, 11)]
    key_cols = [C("f2e8d5"), C("e9dcc2"), C("f2e8d5"), C("e2d2b2")]
    for ri, (ry, kh, n) in enumerate(rows):
        spread = 800 + ri * 34
        x0 = 512 - spread / 2
        kw = spread / n
        for ki in range(n):
            kx = x0 + ki * kw
            col = key_cols[(ki + ri) % len(key_cols)]
            if ri == 0 and ki == 0:
                col = C("e63946")                     # red Esc
            if ri == 1 and ki == n - 1:
                col = C("2ec4b6")                     # teal Enter
            poly([(kx + 4, ry), (kx + kw - 4, ry),
                  (kx + kw - 1, ry + kh), (kx + 1, ry + kh)], col)
    # spacebar
    poly([(330, 966), (694, 966), (700, 998), (324, 998)], C("f2e8d5"))

    orange, orange_d = C("f59b3c"), C("d97a26")
    cream, pink = C("fff3dd"), C("f28bab")

    # ---- tail curling over the keys, left ---------------------------------
    curve([(330, 880), (210, 920), (120, 900), (105, 830)], 62, INK)
    curve([(330, 880), (210, 920), (120, 900), (105, 830)], 46, orange)
    for tx, ty in [(250, 912), (180, 908), (128, 872)]:
        line(tx, ty - 20, tx - 6, ty + 20, 13, orange_d)

    # ---- body sitting ON the keyboard -------------------------------------
    ellipse(512, 790, 292, 196, INK)
    ellipse(512, 786, 278, 184, orange)
    ellipse(512, 836, 146, 122, cream)                # belly
    for sx in (300, 724):                             # haunch stripes
        arc(sx, 790, 66, 96, -0.9, 0.9, 15, orange_d)
        arc(sx, 790, 40, 66, -0.9, 0.9, 13, orange_d)

    # ---- planted paw (right): pressed flat on the keys --------------------
    curve([(668, 742), (748, 822), (782, 892)], 104, INK)
    curve([(668, 742), (748, 822), (782, 892)], 86, orange)
    # the key being mashed glows under the paw
    rrect(676, 896, 908, 966, 12, C("ffd23f"))
    ellipse(792, 918, 104, 52, INK)
    ellipse(792, 914, 94, 44, orange)
    for tx in (736, 792, 848):                        # toe separations
        line(tx, 892, tx, 928, 7, INK)
    # click starburst bursting out from under the planted paw
    for x1, y1, x2, y2 in [(672, 884, 636, 856), (700, 856, 678, 820),
                           (884, 884, 922, 856), (912, 922, 952, 912),
                           (660, 934, 620, 944)]:
        line(x1, y1, x2, y2, 12, C("ffd23f"))

    # ---- head -------------------------------------------------------------
    # ears
    for sgn in (-1, 1):
        ex = 512 + sgn * 168
        poly([(ex - sgn * 108, 392), (ex + sgn * 22, 196),
              (ex + sgn * 118, 356)], INK)
        poly([(ex - sgn * 88, 378), (ex + sgn * 20, 226),
              (ex + sgn * 96, 348)], orange)
        poly([(ex - sgn * 48, 356), (ex + sgn * 16, 262),
              (ex + sgn * 58, 338)], pink)
    ellipse(512, 482, 262, 224, INK)
    ellipse(512, 478, 250, 212, orange)
    # forehead stripes
    for sx, ln in [(452, 58), (512, 70), (572, 58)]:
        line(sx, 292, sx, 292 + ln, 17, orange_d)
    # cheek stripes
    for sgn in (-1, 1):
        line(512 + sgn * 238, 520, 512 + sgn * 182, 536, 14, orange_d)
        line(512 + sgn * 232, 572, 512 + sgn * 180, 580, 14, orange_d)
    # muzzle
    ellipse(512, 588, 132, 84, cream)

    # ---- innocent denying face --------------------------------------------
    # raised brows, high and arched: "who, me?"
    arc(408, 392, 66, 40, math.pi * 1.08, math.pi * 1.92, 15, INK)
    arc(616, 392, 66, 40, math.pi * 1.08, math.pi * 1.92, 15, INK)
    for ex in (408, 616):                             # huge wide eyes
        ellipse(ex, 472, 62, 76, INK)
        ellipse(ex, 472, 54, 68, C("ffffff"))
        ellipse(ex - 20, 452, 30, 38, C("e8a020"))    # iris, glancing aside
        ellipse(ex - 22, 452, 15, 24, C("14100c"))    # pupil
        ellipse(ex - 30, 436, 9, 12, C("ffffff"))     # highlight
    # nose + tiny "o" mouth of denial
    poly([(486, 552), (538, 552), (512, 582)], C("e56b8c"))
    line(486, 552, 538, 552, 6, INK)
    ellipse(512, 622, 21, 26, INK)
    ellipse(512, 622, 13, 18, C("7a2e35"))
    # blush + whiskers
    for sgn in (-1, 1):
        ellipse(512 + sgn * 168, 580, 40, 22, C("f6b17a"))
        for wy, tilt in [(556, -26), (588, 0), (620, 26)]:
            line(512 + sgn * 96, wy, 512 + sgn * 262, wy + tilt, 6, C("fff7e8"))

    # sweat drop: caught!
    poly([(238, 300), (206, 372), (270, 372)], C("4de8ff"))
    ellipse(238, 372, 33, 30, C("4de8ff"))
    ellipse(226, 366, 9, 13, C("d8fbff"))

    # ---- raised paw (left): palm out, "not me!" ----------------------------
    curve([(330, 724), (252, 646), (214, 580)], 104, INK)
    curve([(330, 724), (252, 646), (214, 580)], 86, orange)
    ellipse(202, 522, 76, 90, INK)
    ellipse(202, 518, 66, 80, orange)
    ellipse(202, 548, 34, 28, pink)                   # main pad
    for tx, ty in [(158, 486), (190, 468), (224, 468), (250, 490)]:
        ellipse(tx, ty, 15, 19, pink)                 # toe beans

    # ---- twist: a keycap stuck to the forehead -----------------------------
    cx, cy, s, a = 664, 330, 52, -0.24
    corners = []
    for dx, dy in [(-s, -s), (s, -s), (s, s), (-s, s)]:
        corners.append((cx + dx * math.cos(a) - dy * math.sin(a),
                        cy + dx * math.sin(a) + dy * math.cos(a)))
    poly([(x + 7, y + 10) for x, y in corners], C("b35c1e"))   # shadow
    poly(corners, INK)
    inner = [(cx + (x - cx) * 0.86, cy + (y - cy) * 0.86) for x, y in corners]
    poly(inner, cream)
    text("?", cx - 20, cy - 30, 8.8, C("c92a3a"))


def encode_png(rgb):
    raw = bytearray()
    stride = W * 3
    for y in range(H):
        raw.append(0)
        raw += rgb[y * stride:(y + 1) * stride]

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) +
            chunk(b"IDAT", zlib.compress(bytes(raw), 9)) +
            chunk(b"IEND", b""))


def main():
    draw()
    # box downsample SSxSS -> 1024x1024
    out = bytearray(W * H * 3)
    n = SS * SS
    for y in range(H):
        for x in range(W):
            r = g = b = 0
            for dy in range(SS):
                base = ((y * SS + dy) * SW + x * SS) * 3
                for dx in range(SS):
                    i = base + dx * 3
                    r += buf[i]; g += buf[i + 1]; b += buf[i + 2]
            o = (y * W + x) * 3
            out[o], out[o + 1], out[o + 2] = r // n, g // n, b // n
    dest_dir = os.environ.get("MAKEFUN_OUTPUT_DIR") or "/output"
    os.makedirs(dest_dir, exist_ok=True)
    with open(os.path.join(dest_dir, "entry.png"), "wb") as fh:
        fh.write(encode_png(out))


if __name__ == "__main__":
    main()
