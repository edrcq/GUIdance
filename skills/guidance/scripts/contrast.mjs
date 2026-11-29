#!/usr/bin/env node
// WCAG 2.x contrast ratio of colour pairs. No dependencies.
//
//   node contrast.mjs 999999/ffffff 1f2328/ffffff=3 "rgba(0,0,0,.6)/#fff"
//   node contrast.mjs --lum 0b57d0
//
// A pair is FOREGROUND/BACKGROUND, with an optional =THRESHOLD (default 4.5).
// A colour is 3, 4, 6 or 8 hex digits, with or without #, or rgb() / rgba().
// A translucent foreground is drawn over the background first; the background
// must be opaque. Ratios are cut to two decimals, never rounded up: 4.499 is 4.49.
// contrast.py is the same tool for Python and prints the same lines.

const CLOSE = 0.3; // a ratio this near its threshold is worth a second check

const HELP = `WCAG 2.x contrast ratio of colour pairs.

    node contrast.mjs 999999/ffffff 1f2328/ffffff=3 "rgba(0,0,0,.6)/#fff"
    node contrast.mjs --lum 0b57d0

A pair is FOREGROUND/BACKGROUND, with an optional =THRESHOLD (default 4.5).
A colour is 3, 4, 6 or 8 hex digits, with or without #, or rgb() / rgba().
A translucent foreground is drawn over the background first; the background
must be opaque. Ratios are cut to two decimals, never rounded up: 4.499 is 4.49.`;

function parse(text) {
  const s = text.trim().toLowerCase();
  const m = /^rgba?\((.*)\)$/.exec(s);
  let rgb, a;
  if (m) {
    const parts = m[1].trim().split(/[\s,/]+/).filter(Boolean);
    if (parts.length !== 3 && parts.length !== 4) throw new Error('not a colour: ' + text);
    const channel = (p) => (p.endsWith('%') ? parseFloat(p) * 2.55 : parseFloat(p));
    const alpha = (p) => (p.endsWith('%') ? parseFloat(p) / 100 : parseFloat(p));
    rgb = parts.slice(0, 3).map(channel);
    a = parts.length === 4 ? alpha(parts[3]) : 1;
  } else {
    let h = s.replace(/^#/, '');
    if (!/^([0-9a-f]{3}|[0-9a-f]{4}|[0-9a-f]{6}|[0-9a-f]{8})$/.test(h)) throw new Error('not a colour: ' + text);
    if (h.length <= 4) h = [...h].map((c) => c + c).join('');
    rgb = [0, 2, 4].map((i) => parseInt(h.slice(i, i + 2), 16));
    a = h.length === 8 ? parseInt(h.slice(6, 8), 16) / 255 : 1;
  }
  if (rgb.some((c) => Number.isNaN(c) || c < 0 || c > 255) || Number.isNaN(a) || a < 0 || a > 1) {
    throw new Error('out of range: ' + text);
  }
  return { rgb, a };
}

function luminance(rgb) {
  const [r, g, b] = rgb.map((c) => {
    const v = c / 255;
    return v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4;
  });
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

const name = (rgb) => '#' + rgb.map((c) => Math.floor(c + 0.5).toString(16).padStart(2, '0')).join('');

function splitPair(arg) {
  let threshold = 4.5;
  const m = /=([0-9.]+)$/.exec(arg);
  if (m) {
    threshold = parseFloat(m[1]);
    arg = arg.slice(0, m.index);
  }
  let depth = 0;
  for (let i = 0; i < arg.length; i++) {
    const ch = arg[i];
    if (ch === '(') depth++;
    else if (ch === ')') depth--;
    else if (ch === '/' && depth === 0) return [arg.slice(0, i), arg.slice(i + 1), threshold];
  }
  throw new Error('expected FOREGROUND/BACKGROUND: ' + arg);
}

function pairLine(arg) {
  const [fgText, bgText, threshold] = splitPair(arg);
  const fg = parse(fgText);
  const bg = parse(bgText);
  if (bg.a < 1) throw new Error('the background must be opaque: ' + bgText);
  // the screen shows whole channel values, so the blend is rounded like a pixel
  const front = fg.rgb.map((f, i) => Math.floor(f * fg.a + bg.rgb[i] * (1 - fg.a) + 0.5));
  const lFront = luminance(front);
  const lBack = luminance(bg.rgb);
  const ratio = (Math.max(lFront, lBack) + 0.05) / (Math.min(lFront, lBack) + 0.05);
  const cut = Math.floor(ratio * 100 + 1e-9) / 100;
  let verdict = ratio >= threshold ? 'pass' : 'FAIL';
  if (Math.abs(ratio - threshold) < CLOSE) verdict += ' (close)';
  const drawn = fg.a === 1 ? '' : ` (${name(fg.rgb)} at ${Math.floor(fg.a * 100 + 0.5)}%)`;
  return `${name(front)}${drawn} on ${name(bg.rgb)}  L ${lFront.toFixed(5)} / ${lBack.toFixed(5)}  ${cut.toFixed(2)}:1  needs ${threshold}  ${verdict}`;
}

function main(argv) {
  if (argv.length === 0 || argv[0] === '-h' || argv[0] === '--help') {
    console.log(HELP);
    return 0;
  }
  try {
    if (argv[0] === '--lum') {
      for (const text of argv.slice(1)) {
        const { rgb, a } = parse(text);
        if (a < 1) throw new Error('luminance needs an opaque colour: ' + text);
        console.log(`${name(rgb)}  L ${luminance(rgb).toFixed(5)}`);
      }
    } else {
      for (const arg of argv) console.log(pairLine(arg));
    }
  } catch (err) {
    console.error('error: ' + err.message);
    return 2;
  }
  return 0;
}

process.exitCode = main(process.argv.slice(2));
