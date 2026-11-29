# Contrast of two colours [WCAG-1.4.3]

Two ways to get a ratio. Use the script whenever you can run a command: it is exact and takes every pair in one call. Work by hand only when nothing can run code.

## With the script

`scripts/contrast.py` (Python 3) and `scripts/contrast.mjs` (Node) are in the skill's folder, the one that holds `SKILL.md`. They take the same arguments, print the same lines and need nothing installed. Use whichever runtime the machine has, with the script's full path:

```
python <skill folder>/scripts/contrast.py 999999/ffffff 6e7781/ffffff=3 "rgba(0,0,0,.6)/#fff"
node <skill folder>/scripts/contrast.mjs --lum 0b57d0
```

- A pair is `foreground/background`. Add `=3` for a 3:1 threshold; without it the threshold is 4.5. Colours are 3, 4, 6 or 8 hex digits, with or without `#`, or `rgb()` and `rgba()`. Quote each argument.
- A translucent foreground is blended with its background first, so `opacity` and alpha colours need no separate step. The background must be opaque: for a translucent layer, give the colour it ends up as.
- Each line gives the two luminances, the ratio cut to two decimals (never rounded up), the threshold, `pass` or `FAIL`, and `(close)` when the ratio is within 0.3 of the threshold.
- `--lum` prints the luminance of each colour alone: `building.md` needs it to place the brand colour.
- The scripts read no file and write none. Run nothing else from the skill's folder.

Report the ratios as the script printed them and say they were computed with it. Name the pairs marked `(close)`: they have no margin, and a rendering difference (font smoothing, a translucent layer the code did not show) can tip them.

If the command is refused, or the machine has neither Python nor Node, work by hand.

## By hand

1. Luminance of each colour: add its three values from `references/data/colour/luminance-table.md`, the red pair's R, the green pair's G and the blue pair's B. The table has every channel value, so there is no power to compute.
2. Ratio = (lighter L + 0.05) / (darker L + 0.05). Show the working and round down: 4.499 fails 4.5.

This is arithmetic done by hand: say so when you report ratios, and name the pairs within 0.3 of their threshold so the user can verify those themselves.

Keep the work small: compute each colour's luminance once and keep it in a working table of colours and luminances, then every ratio is one division. A colour used on several surfaces only needs checking against the surface closest to it in luminance: the others have more contrast.

The formula behind the table, for reference: each channel c (0 to 255) gives v = c / 255, then linear = v / 12.92 if v <= 0.04045, else ((v + 0.055) / 1.055) ^ 2.4; luminance L = 0.2126 R + 0.7152 G + 0.0722 B on the linear values.
