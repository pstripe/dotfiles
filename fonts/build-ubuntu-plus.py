#!/usr/bin/env python3
"""Build "UbuntuSansMono NFP Plus": UbuntuSansMono Nerd Font Propo + missing TUI symbols.

Ubuntu Sans Mono lacks geometric shapes / dingbats / misc technical symbols that
TUIs (e.g. Claude Code: ◯ ○ ● ✳ ✻ ⏺ ⎿ ⏵) draw. macOS then falls back to random
fonts (◯ comes from Hiragino Sans at CJK width) and Alacritty renders them
unscaled, overflowing the cell. This script copies ONLY the missing codepoints
from monospaced donors (DejaVu Sans Mono, then JuliaMono for what DejaVu lacks),
scales them to the Ubuntu cell width and fits them into the cell, and renames
the family so it does not clash with the original.

Run via `make fonts` (resolves fonttools and donor fonts through nix), or:

    python3 build-ubuntu-plus.py --src ~/Library/Fonts --out ~/Library/Fonts \
        --dejavu <dir with DejaVuSansMono*.ttf> --julia <dir with JuliaMono-*.ttf>
"""

import argparse
import glob
import os
import sys
import unicodedata

from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.recordingPen import DecomposingRecordingPen
from fontTools.pens.transformPen import TransformPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont

SRC_GLOB = "UbuntuSansMonoNerdFontPropo-*.ttf"
OLD_FAMILY = "UbuntuSansMono NFP"
OLD_FAMILY_LONG = "UbuntuSansMono Nerd Font Propo"
OLD_PS = "UbuntuSansMonoNFP"
NEW_FAMILY = "UbuntuSansMono NFP Plus"
NEW_PS = "UbuntuSansMonoNFPPlus"
OUT_PREFIX = "UbuntuSansMonoNFPPlus"

# Unicode blocks to complete (only codepoints missing in the source are added).
RANGES = [
    (0x2190, 0x21FF),  # Arrows
    (0x2300, 0x23FF),  # Miscellaneous Technical (⎿ ⏵ ⏺ ...)
    (0x25A0, 0x25FF),  # Geometric Shapes (◯ ○ ● ◐ ◑ ...)
    (0x2600, 0x26FF),  # Miscellaneous Symbols
    (0x2700, 0x27BF),  # Dingbats (✳ ✻ ✶ ✽ ...)
    (0x27F0, 0x27FF),  # Supplemental Arrows-A
    (0x2800, 0x28FF),  # Braille Patterns (spinners, graphs)
    (0x2B00, 0x2BFF),  # Miscellaneous Symbols and Arrows
]

# Ubuntu style -> donor weight (symbols stay upright in italic styles).
DEJAVU_WEIGHT = {
    "Regular": "DejaVuSansMono.ttf",
    "Italic": "DejaVuSansMono.ttf",
    "Medium": "DejaVuSansMono.ttf",
    "MediumItalic": "DejaVuSansMono.ttf",
    "SemiBold": "DejaVuSansMono-Bold.ttf",
    "SemiBoldItalic": "DejaVuSansMono-Bold.ttf",
    "Bold": "DejaVuSansMono-Bold.ttf",
    "BoldItalic": "DejaVuSansMono-Bold.ttf",
}
JULIA_WEIGHT = {
    "Regular": "JuliaMono-Regular.ttf",
    "Italic": "JuliaMono-Regular.ttf",
    "Medium": "JuliaMono-Medium.ttf",
    "MediumItalic": "JuliaMono-Medium.ttf",
    "SemiBold": "JuliaMono-SemiBold.ttf",
    "SemiBoldItalic": "JuliaMono-SemiBold.ttf",
    "Bold": "JuliaMono-Bold.ttf",
    "BoldItalic": "JuliaMono-Bold.ttf",
}


class Donor:
    def __init__(self, path):
        self.font = TTFont(path)
        self.cmap = self.font.getBestCmap()
        self.glyphset = self.font.getGlyphSet()
        self.upm = self.font["head"].unitsPerEm
        # Monospaced donor: the cell is the advance of "M".
        self.cell = self.font["hmtx"][self.cmap[ord("M")]][0]


def bounds(glyphset, name, transform):
    pen = BoundsPen(glyphset)
    glyphset[name].draw(TransformPen(pen, transform))
    return pen.bounds


def copy_glyph(donor, cp, cell_w, ascent, descent):
    """Return a TTGlyph of donor's glyph for cp fitted into the target cell."""
    name = donor.cmap[cp]
    s = cell_w / donor.cell  # map donor cell onto target cell
    b = bounds(donor.glyphset, name, (s, 0, 0, s, 0, 0))
    if b is None:  # empty glyph (e.g. U+2800 BRAILLE PATTERN BLANK)
        return TTGlyphPen(None).glyph()

    x0, y0, x1, y1 = b
    dx = dy = 0.0
    if x0 < 0 or x1 > cell_w or y0 < descent or y1 > ascent:
        # Overflows the cell: shrink around the glyph centre and re-centre.
        k = min(
            1.0,
            cell_w / (x1 - x0) if x1 > x0 else 1.0,
            (ascent - descent) / (y1 - y0) if y1 > y0 else 1.0,
        )
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        s *= k
        hw, hh = (x1 - x0) * k / 2, (y1 - y0) * k / 2
        ncx = cell_w / 2
        ncy = min(max(cy, descent + hh), ascent - hh)
        # new = old_scaled_point * k + offset, where old_scaled = s_old * p
        dx = ncx - cx * k
        dy = ncy - cy * k

    rec = DecomposingRecordingPen(donor.glyphset)  # flatten composites
    donor.glyphset[name].draw(rec)
    pen = TTGlyphPen(None)
    rec.replay(TransformPen(pen, (s, 0, 0, s, dx, dy)))
    return pen.glyph()


def rename(font):
    for rec in font["name"].names:
        if rec.nameID not in (1, 3, 4, 6, 16, 18, 21):
            continue
        text = rec.toUnicode()
        if rec.nameID == 6:
            new = text.replace(OLD_PS, NEW_PS)
        else:
            new = text.replace(OLD_FAMILY_LONG, NEW_FAMILY).replace(OLD_FAMILY, NEW_FAMILY)
            # Avoid "Plus Plus" if the long name was already replaced.
            new = new.replace(NEW_FAMILY + " Plus", NEW_FAMILY)
        if new != text:
            rec.string = new


def build(src_path, dejavu, julia, out_dir):
    style = os.path.basename(src_path)[len("UbuntuSansMonoNerdFontPropo-"):-len(".ttf")]
    font = TTFont(src_path)
    cmap = font.getBestCmap()
    cell_w = font["hmtx"][cmap[ord("M")]][0]
    ascent = font["hhea"].ascent
    descent = font["hhea"].descent

    donors = [Donor(os.path.join(dejavu, DEJAVU_WEIGHT[style])),
              Donor(os.path.join(julia, JULIA_WEIGHT[style]))]

    glyf = font["glyf"]
    hmtx = font["hmtx"]
    order = list(font.getGlyphOrder())
    existing = set(order)
    added = {}  # codepoint -> glyph name
    used = {"DejaVu": 0, "JuliaMono": 0}

    for lo, hi in RANGES:
        for cp in range(lo, hi + 1):
            if cp in cmap:
                continue
            # Wide (emoji-presentation) chars take two cells in a terminal and are
            # better left to Apple Color Emoji: ✅ ❌ ⭐ ⚡ ⌛ ☕ ...
            if unicodedata.east_asian_width(chr(cp)) in ("W", "F"):
                continue
            for label, donor in zip(("DejaVu", "JuliaMono"), donors):
                if cp in donor.cmap:
                    break
            else:
                continue
            glyph = copy_glyph(donor, cp, cell_w, ascent, descent)
            gname = "uni%04X" % cp
            while gname in existing:
                gname += ".plus"
            existing.add(gname)
            order.append(gname)
            glyf.glyphs[gname] = glyph
            glyph.recalcBounds(glyf)
            lsb = getattr(glyph, "xMin", 0) if glyph.numberOfContours else 0
            hmtx.metrics[gname] = (cell_w, lsb)
            added[cp] = gname
            used[label] += 1

    font.setGlyphOrder(order)
    glyf.glyphOrder = order
    for table in font["cmap"].tables:
        if table.isUnicode():
            table.cmap.update(added)

    rename(font)
    out = os.path.join(out_dir, "%s-%s.ttf" % (OUT_PREFIX, style))
    font.save(out)
    return out, added, used


def ranges_str(cps):
    out, start, prev = [], None, None
    for cp in sorted(cps):
        if start is None:
            start = prev = cp
        elif cp == prev + 1:
            prev = cp
        else:
            out.append((start, prev))
            start = prev = cp
    if start is not None:
        out.append((start, prev))
    return ", ".join("U+%04X" % a if a == b else "U+%04X–%04X" % (a, b) for a, b in out)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--src", default=os.path.expanduser("~/Library/Fonts"))
    ap.add_argument("--out", default=os.path.expanduser("~/Library/Fonts"))
    ap.add_argument("--dejavu", required=True, help="dir with DejaVuSansMono*.ttf")
    ap.add_argument("--julia", required=True, help="dir with JuliaMono-*.ttf")
    ap.add_argument("-v", "--verbose", action="store_true")
    args = ap.parse_args()

    sources = sorted(glob.glob(os.path.join(args.src, SRC_GLOB)))
    if not sources:
        sys.exit("no %s in %s" % (SRC_GLOB, args.src))
    os.makedirs(args.out, exist_ok=True)
    for src in sources:
        out, added, used = build(src, args.dejavu, args.julia, args.out)
        print("%s: +%d glyphs (DejaVu %d, JuliaMono %d)" % (out, len(added), used["DejaVu"], used["JuliaMono"]))
        if args.verbose:
            print("  " + ranges_str(added))


if __name__ == "__main__":
    main()
