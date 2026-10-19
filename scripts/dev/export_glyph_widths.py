#!/usr/bin/env python3
"""Write skill/dwdg-slides/assets/glyph_widths.json.

The skill has to measure whether a line of text fits a box, and the fonts
the brand uses are licensed (Futura, Arial, Trebuchet MS), so no font file
may travel with it. A table of advance widths is a measurement, not the
typeface: one number per character, in units of one thousandth of an em,
which is enough to lay out a line and useless for rendering text.

The faces are the ones the master actually resolves to:

    Trebuchet MS   the slide master's titleStyle names it, so every page
                   title and every cover title is set in it
    Arial          the theme's minorFont, and what every body slot names
    Futura Medium  the theme's majorFont, for anything that asks for +mj-lt

    python3 scripts/dev/export_glyph_widths.py
"""
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
OUT = REPO / "skill/dwdg-slides/assets/glyph_widths.json"
REF_PX = 10000          # measured at this pixel size and scaled to 1/1000 em
UNITS_PER_EM = 1000

FACES = {
    "Trebuchet MS|regular": ("/System/Library/Fonts/Supplemental/Trebuchet MS.ttf", 0),
    "Trebuchet MS|bold": ("/System/Library/Fonts/Supplemental/Trebuchet MS Bold.ttf", 0),
    "Arial|regular": ("/System/Library/Fonts/Supplemental/Arial.ttf", 0),
    "Arial|bold": ("/System/Library/Fonts/Supplemental/Arial Bold.ttf", 0),
    "Futura Medium|regular": ("/System/Library/Fonts/Supplemental/Futura.ttc", 0),
    "Futura Medium|bold": ("/System/Library/Fonts/Supplemental/Futura.ttc", 2),
}

# 0x2013 and 0x2014 are left out on purpose: the house bans them, and this
# file must carry no dash of its own. A dash in a deck measures at the
# default advance, and check_deck reports it as a banned character anyway.
EXTRA = [0x2018, 0x2019, 0x201C, 0x201D, 0x2022, 0x2026, 0x20AC,
         0x2192, 0x2190, 0x00B0, 0x00B1, 0x00D7, 0x00F7, 0x2264, 0x2265, 0x00A9,
         0x00AE, 0x2122, 0x00B2, 0x00B3, 0x00B9, 0x2070, 0x2074, 0x2075, 0x2076,
         0x2077, 0x2078, 0x2079, 0x207A, 0x207B, 0x2010, 0x2011, 0x2012, 0x2015,
         0x00A0, 0x202F, 0x2009, 0x2212]

CHARS = ([chr(cp) for cp in range(0x20, 0x7F)]
         + [chr(cp) for cp in range(0xA0, 0x180)]
         + [chr(cp) for cp in EXTRA])


def main():
    from PIL import ImageFont

    faces = {}
    for name, (path, index) in FACES.items():
        if not Path(path).exists():
            print("MISSING %s (%s)" % (name, path))
            return 1
        font = ImageFont.truetype(path, REF_PX, index=index)
        family, style = font.getname()
        advance = {}
        for ch in CHARS:
            try:
                width = font.getlength(ch)
            except Exception:  # noqa: BLE001 - the face has no glyph for it
                continue
            advance[ch] = round(width / REF_PX * UNITS_PER_EM, 1)
        faces[name] = {
            "file_family": family,
            "file_style": style,
            "default_advance": advance.get("n", 500.0),
            "advance": advance,
        }
        print("%-26s %-20s %-10s %d glyph(s), space %.1f, n %.1f, M %.1f"
              % (name, family, style, len(advance), advance.get(" ", 0),
                 advance.get("n", 0), advance.get("M", 0)))

    doc = {
        "units_per_em": UNITS_PER_EM,
        "note": ("Advance width of each character in thousandths of an em. "
                 "Width of a string at size S points = sum(advance) / 1000 * S, "
                 "in points; one point is 12700 EMU. Measured with Pillow on the "
                 "installed faces; kerning pairs are not included, so a measured "
                 "line reads a shade wider than PowerPoint draws it, which is the "
                 "safe direction for a fit test."),
        "faces": faces,
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(doc, ensure_ascii=False, indent=1, sort_keys=True) + "\n",
                   encoding="utf-8")
    print("wrote %s (%d bytes)" % (OUT, OUT.stat().st_size))
    return 0


if __name__ == "__main__":
    sys.exit(main())
