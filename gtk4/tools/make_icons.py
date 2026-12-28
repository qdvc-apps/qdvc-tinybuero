#!/usr/bin/env python3
"""Writes data/icons/ from the shared branding (../branding/svg), so the GNOME
edition uses the same artwork as the Mac and Android apps:

- the app icon: the smiling ü on its light tile (the macOS icon's design);
- its symbolic icon: the ü in one colour, cropped to the glyph;
- the three app icons (Longpages, Glidedecks, Flipfiles), shown in each
  window's header bar;
- the three document icons, which the MIME types name (data/*.mime.xml).

Every icon is named with the app ID as its prefix, because a Flatpak exports
only icons named that way. Run it again after changing the branding.
"""

import os
import re
import shutil
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SVG = os.path.join(os.path.dirname(HERE), "branding", "svg")
OUT = os.path.join(HERE, "data", "icons", "hicolor")
APP_ID = "qdvc.tinybuero.gtk4app"


def put(src: str, context: str, name: str, transform=None) -> None:
    folder = os.path.join(OUT, context)
    os.makedirs(folder, exist_ok=True)
    dst = os.path.join(folder, name + ".svg")
    if transform is None:
        shutil.copyfile(os.path.join(SVG, src), dst)
    else:
        with open(os.path.join(SVG, src), encoding="utf-8") as f:
            text = transform(f.read())
        with open(dst, "w", encoding="utf-8") as f:
            f.write(text)
    print("wrote", os.path.relpath(dst, HERE))


def symbolic(text: str) -> str:
    # Crop to the glyph (eyes and bowl span about x 333–691, y 281–751) and use one colour.
    text = re.sub(r'width="1024" height="1024" viewBox="0 0 1024 1024"',
                  'width="16" height="16" viewBox="272 276 480 480"', text, count=1)
    return text.replace('fill="#000000"', 'fill="#2e3436"')


def main() -> int:
    if not os.path.isdir(SVG):
        print(f"error: {SVG} not found", file=sys.stderr)
        return 1
    put("app-tinybuero-light-macos.svg", "scalable/apps", APP_ID)
    put("app-tinybuero-adaptive-monochrome.svg", "symbolic/apps", APP_ID + "-symbolic", symbolic)
    for app in ("longpages", "glidedecks", "flipfiles"):
        put(f"app-{app}-macos.svg", "scalable/apps", f"{APP_ID}-{app}")
    for kind in ("longpage", "glidedeck", "flipfile"):
        put(f"doc-{kind}.svg", "scalable/mimetypes", f"{APP_ID}-{kind}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
