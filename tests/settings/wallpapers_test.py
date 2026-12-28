"""Going from one wallpaper to the next: which comes, and that it goes on being shown the same way."""
import os, sys, tempfile, unittest, unittest.mock
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common

HOME = tempfile.mkdtemp()
os.environ.update(XDG_CONFIG_HOME=HOME + "/c", XDG_DATA_HOME=HOME + "/d", LUMEN_BACKEND="wayland", XDG_RUNTIME_DIR=HOME)
for name in ("lumen_store", "lumen_system", "lumen_transition", "lumen_wl", "lumen_session", "lumen_session_wayland",
             "lumen_session_x11"):
    common.load(name)
store, system = common.load("lumen_store"), common.load("lumen_system")
w = common.load("lumen_wallpapers")


def screen(name, x):
    out = system.Output(name)
    out.on, out.mode, out.rotation, out.x = True, "100x50", "normal", x
    return out


class Case(unittest.TestCase):
    def setUp(self):
        import gi
        gi.require_version("GdkPixbuf", "2.0")
        from gi.repository import GdkPixbuf
        os.makedirs(w.KEPT, exist_ok=True)
        for name in "abc":
            pix = GdkPixbuf.Pixbuf.new(GdkPixbuf.Colorspace.RGB, False, 8, 40, 10)
            pix.savev(self.at(name), "png", [], [])
        store.set("look", w.ORDER, "string", "name")

    def at(self, name):
        return "%s/%s.png" % (w.KEPT, name)

    def turn(self, now, screens=2):
        shown = {}
        with unittest.mock.patch.multiple(
                w.SESSION, outputs=lambda: [screen("A", 0), screen("B", 100)][:screens], pictures=lambda o: now,
                recorded=lambda: [], show=lambda outputs, pictures: shown.update(pictures)):
            self.assertIsNone(w.turn())
        return shown

    def test_how_often(self):
        for value, seconds in ((0, 0), (30, 30), (1, w.LEAST), (-4, 0), (99999999999, w.MOST)):
            store.set("look", w.EVERY, "int", value)
            self.assertEqual(w.every(), seconds)

    def test_the_same_on_all_stays_so(self):
        self.assertEqual(self.turn({"A": (self.at("a"), 5), "B": (self.at("a"), 3)}),
                         {"A": (self.at("b"), 5), "B": (self.at("b"), 3)})
        self.assertEqual(self.turn({"A": (self.at("c"), 5)}, 1), {"A": (self.at("a"), 5)}, "after the last, the first")

    def test_one_on_each_stays_so(self):
        found = self.turn({"A": (self.at("a"), 5), "B": (self.at("b"), 5)})
        self.assertEqual({n: p for n, (p, f) in found.items()}, {"A": self.at("b"), "B": self.at("c")})

    def test_one_across_all_stays_so(self):
        parts, error = w.cut(self.at("a"), [screen("A", 0), screen("B", 100)])
        self.assertIsNone(error)
        found = self.turn(parts)
        self.assertEqual(w.span_source(found), self.at("b"))
        self.assertEqual({os.path.dirname(p) for p, f in found.values()}, {w.SPAN})
        self.assertEqual(sorted(os.listdir(w.SPAN)), sorted([os.path.basename(p) for p, f in found.values()] + ["source"]),
                         "the parts of the one before are gone")

    def test_at_random_never_the_same(self):
        store.set("look", w.ORDER, "string", "random")
        for _i in range(30):
            self.assertNotEqual(self.turn({"A": (self.at("a"), 5)}, 1)["A"][0], self.at("a"))

    def test_one_that_cannot_be_read_is_passed_over(self):
        with open(self.at("b"), "r+b") as f:
            f.truncate(30)
        self.assertEqual(self.turn({"A": (self.at("a"), 5)}, 1), {"A": (self.at("c"), 5)})
        with open(self.at("c"), "w") as f:
            f.write("no")
        self.assertEqual(self.turn({"A": (self.at("a"), 5)}, 1), {}, "none is left")

    def test_a_photo_to_be_turned(self):
        from gi.repository import GdkPixbuf
        import subprocess
        photo = HOME + "/photo.jpg"         # red above as it is seen, taken with the camera on its side
        subprocess.run(["convert", "-size", "200x100", "xc:red", "-size", "200x100", "xc:blue", "-append", "-rotate", "-90",
                        "-strip", photo], check=True)
        with open(photo, "rb") as f:
            data = f.read()
        exif = b"Exif\0\0MM\0*\0\0\0\x08\0\x01\x01\x12\0\x03\0\0\0\x01\0\x06\0\0\0\0\0\0"
        with open(photo, "wb") as f:
            f.write(data[:2] + b"\xff\xe1" + (len(exif) + 2).to_bytes(2, "big") + exif + data[2:])
        tall = [screen("A", 0), screen("B", 0)]
        tall[1].y = 50
        parts, error = w.cut(photo, tall)
        self.assertIsNone(error)
        seen = {n: tuple(GdkPixbuf.Pixbuf.new_from_file(p).get_pixels()[:3]) for n, (p, f) in parts.items()}
        self.assertGreater(seen["A"][0], 200)
        self.assertGreater(seen["B"][2], 200)

    def test_what_was_left_half_written_goes(self):
        parts, _error = w.cut(self.at("a"), [screen("A", 0), screen("B", 100)])
        left = w.SPAN + "/A-0.png.new"
        open(left, "w").close()
        with unittest.mock.patch.object(w.SESSION, "recorded", lambda: []):
            w.tidy(parts)
        self.assertFalse(os.path.exists(left))

    def test_only_one_changes_it_at_a_time(self):
        import threading, time
        going, most = [], []

        def show(outputs, pictures):
            going.append(1)
            most.append(len(going))
            time.sleep(0.1)
            going.pop()

        with unittest.mock.patch.multiple(w.SESSION, show=show, recorded=lambda: []):
            threads = [threading.Thread(target=w.spread, args=(self.at(n), [screen("A", 0), screen("B", 100)])) for n in "abc"]
            for t in threads:
                t.start()
            for t in threads:
                t.join(10)
        self.assertEqual(most, [1, 1, 1])

    def test_with_only_one_it_stays(self):
        self.assertIsNone(w.after("x", ["x"], "random"))
        self.assertIsNone(w.after("x", [], "name"))


if __name__ == "__main__":
    unittest.main()
