#!/usr/bin/env python3
"""WCAG 2.x contrast ratio of colour pairs. Standard library only.

    python contrast.py 999999/ffffff 1f2328/ffffff=3 "rgba(0,0,0,.6)/#fff"
    python contrast.py --lum 0b57d0

A pair is FOREGROUND/BACKGROUND, with an optional =THRESHOLD (default 4.5).
A colour is 3, 4, 6 or 8 hex digits, with or without #, or rgb() / rgba().
A translucent foreground is drawn over the background first; the background
must be opaque. Ratios are cut to two decimals, never rounded up: 4.499 is 4.49.
contrast.mjs is the same tool for Node and prints the same lines.
"""
import math
import re
import sys

CLOSE = 0.3  # a ratio this near its threshold is worth a second check


def parse(text):
    """Return (r, g, b, alpha) with channels 0-255 and alpha 0-1."""
    s = text.strip().lower()
    m = re.fullmatch(r"rgba?\((.*)\)", s)
    if m:
        parts = [p for p in re.split(r"[\s,/]+", m.group(1).strip()) if p]
        if len(parts) not in (3, 4):
            raise ValueError("not a colour: " + text)

        def channel(p):
            return float(p[:-1]) * 2.55 if p.endswith("%") else float(p)

        def alpha(p):
            return float(p[:-1]) / 100 if p.endswith("%") else float(p)

        rgb = [channel(p) for p in parts[:3]]
        a = alpha(parts[3]) if len(parts) == 4 else 1.0
    else:
        h = s.lstrip("#")
        if not re.fullmatch(r"[0-9a-f]{3}|[0-9a-f]{4}|[0-9a-f]{6}|[0-9a-f]{8}", h):
            raise ValueError("not a colour: " + text)
        if len(h) in (3, 4):
            h = "".join(c * 2 for c in h)
        rgb = [int(h[i:i + 2], 16) for i in (0, 2, 4)]
        a = int(h[6:8], 16) / 255 if len(h) == 8 else 1.0
    if any(c < 0 or c > 255 for c in rgb) or a < 0 or a > 1:
        raise ValueError("out of range: " + text)
    return rgb[0], rgb[1], rgb[2], a


def luminance(rgb):
    def linear(c):
        v = c / 255
        return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4

    r, g, b = (linear(c) for c in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def name(rgb):
    return "#" + "".join("%02x" % int(c + 0.5) for c in rgb)


def split_pair(arg):
    """FG/BG[=T], where the slash is not inside rgb(... / ...)."""
    threshold = 4.5
    m = re.search(r"=([0-9.]+)$", arg)
    if m:
        threshold = float(m.group(1))
        arg = arg[:m.start()]
    depth = 0
    for i, ch in enumerate(arg):
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
        elif ch == "/" and depth == 0:
            return arg[:i], arg[i + 1:], threshold
    raise ValueError("expected FOREGROUND/BACKGROUND: " + arg)


def pair_line(arg):
    fg_text, bg_text, threshold = split_pair(arg)
    fr, fg, fb, fa = parse(fg_text)
    br, bg, bb, ba = parse(bg_text)
    if ba < 1:
        raise ValueError("the background must be opaque: " + bg_text)
    back = (br, bg, bb)
    # the screen shows whole channel values, so the blend is rounded like a pixel
    front = tuple(int(f * fa + b * (1 - fa) + 0.5) for f, b in zip((fr, fg, fb), back))
    l_front, l_back = luminance(front), luminance(back)
    hi, lo = max(l_front, l_back), min(l_front, l_back)
    ratio = (hi + 0.05) / (lo + 0.05)
    cut = math.floor(ratio * 100 + 1e-9) / 100
    verdict = "pass" if ratio >= threshold else "FAIL"
    if abs(ratio - threshold) < CLOSE:
        verdict += " (close)"
    drawn = "" if fa == 1 else " (%s at %d%%)" % (name((fr, fg, fb)), int(fa * 100 + 0.5))
    return "%s%s on %s  L %.5f / %.5f  %.2f:1  needs %s  %s" % (
        name(front), drawn, name(back), l_front, l_back, cut, ("%g" % threshold), verdict)


def main(argv):
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__.strip())
        return 0
    try:
        if argv[0] == "--lum":
            for text in argv[1:]:
                r, g, b, a = parse(text)
                if a < 1:
                    raise ValueError("luminance needs an opaque colour: " + text)
                print("%s  L %.5f" % (name((r, g, b)), luminance((r, g, b))))
        else:
            for arg in argv:
                print(pair_line(arg))
    except ValueError as err:
        print("error: %s" % err, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
