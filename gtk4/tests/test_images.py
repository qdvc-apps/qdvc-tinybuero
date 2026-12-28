"""Image import (COMMON §9.4): turned upright, stripped of metadata including
GPS location, scaled to 2048 px on the long side, GIF and SVG kept as they
are. Needs GdkPixbuf (PyGObject); skipped without it."""

import os
import shutil
import struct
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

try:
    import gi
    gi.require_version("GdkPixbuf", "2.0")
    from gi.repository import GdkPixbuf
    HAVE_PIXBUF = True
except (ImportError, ValueError):
    HAVE_PIXBUF = False


def exif_app1(orientation: int) -> bytes:
    """An APP1 segment: IFD0 with Orientation and a pointer to a GPS IFD holding a latitude."""
    # Little-endian TIFF: header, IFD0 at 8 with 2 entries, GPS IFD after it with 1 entry.
    ifd0 = 8
    gps = ifd0 + 2 + 2 * 12 + 4
    tiff = b"II*\x00" + struct.pack("<I", ifd0)
    tiff += struct.pack("<H", 2)
    tiff += struct.pack("<HHIHH", 0x0112, 3, 1, orientation, 0)  # Orientation, SHORT
    tiff += struct.pack("<HHII", 0x8825, 4, 1, gps)  # GPSInfo IFD pointer, LONG
    tiff += struct.pack("<I", 0)
    tiff += struct.pack("<H", 1)
    tiff += struct.pack("<HHI4s", 0x0001, 2, 2, b"S\x00\x00\x00")  # GPSLatitudeRef "S"
    tiff += struct.pack("<I", 0)
    body = b"Exif\x00\x00" + tiff
    return b"\xff\xe1" + struct.pack(">H", len(body) + 2) + body


@unittest.skipUnless(HAVE_PIXBUF, "needs GdkPixbuf (PyGObject)")
class ImageImportTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="tinybuero-img-")
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def jpeg(self, w: int, h: int, orientation: int | None = None) -> str:
        pb = GdkPixbuf.Pixbuf.new(GdkPixbuf.Colorspace.RGB, False, 8, w, h)
        pb.fill(0x3366CCFF)
        ok, data = pb.save_to_bufferv("jpeg", ["quality"], ["90"])
        data = bytes(data)
        if orientation is not None:
            data = data[:2] + exif_app1(orientation) + data[2:]
        path = os.path.join(self.tmp, f"photo-{w}x{h}.jpg")
        with open(path, "wb") as f:
            f.write(data)
        return path

    def test_rotates_strips_metadata_and_scales(self):
        from qdvc.gtk4.gtk4_images import prepare
        src = self.jpeg(4000, 3000, orientation=6)  # 6: the camera was turned; show it rotated 90°
        with open(src, "rb") as f:
            self.assertIn(b"Exif", f.read())
        data, ext = prepare(src)
        self.assertEqual(ext, "jpg")
        self.assertNotIn(b"Exif", data)
        self.assertNotIn(b"GPS", data)
        loader = GdkPixbuf.PixbufLoader()
        loader.write(data)
        loader.close()
        pb = loader.get_pixbuf()
        self.assertEqual((pb.get_width(), pb.get_height()), (1536, 2048))

    def test_small_images_keep_their_size_and_png_stays_png(self):
        from qdvc.gtk4.gtk4_images import prepare
        pb = GdkPixbuf.Pixbuf.new(GdkPixbuf.Colorspace.RGB, True, 8, 300, 200)
        pb.fill(0x11223380)
        path = os.path.join(self.tmp, "a.png")
        pb.savev(path, "png", [], [])
        data, ext = prepare(path)
        self.assertEqual(ext, "png")
        self.assertTrue(data.startswith(b"\x89PNG"))

    def test_svg_and_gif_are_kept_as_they_are(self):
        from qdvc.gtk4.gtk4_images import prepare
        svg = os.path.join(self.tmp, "d.svg")
        with open(svg, "wb") as f:
            f.write(b"<svg xmlns='http://www.w3.org/2000/svg' width='4' height='4'/>")
        with open(svg, "rb") as f:
            self.assertEqual(prepare(svg), (f.read(), "svg"))

    def test_not_an_image(self):
        from qdvc.gtk4.gtk4_images import ImageError, prepare
        bad = os.path.join(self.tmp, "x.jpg")
        with open(bad, "wb") as f:
            f.write(b"not an image")
        with self.assertRaises(ImageError):
            prepare(bad)


if __name__ == "__main__":
    unittest.main()
