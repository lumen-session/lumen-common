"""The change from one wallpaper to another: what is drawn, and that without it the wallpaper changes all the same."""
import json, os, sys, tempfile, time, unittest, unittest.mock
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common
import cairo

HOME = tempfile.mkdtemp()
os.environ.update(XDG_CONFIG_HOME=HOME)
store = common.load("lumen_store")
system = common.load("lumen_system")
t = common.load("lumen_transition")

LEFT, RIGHT = {"x": 0, "y": 0, "w": 100, "h": 50}, {"x": 100, "y": 0, "w": 100, "h": 50}


def full(colour, form=cairo.FORMAT_RGB24, w=100, h=50):
    surface = cairo.ImageSurface(form, w, h)
    cr = cairo.Context(surface)
    cr.set_source_rgb(*colour)
    cr.paint()
    surface.flush()
    return surface


class Case(unittest.TestCase):
    def drawn(self, effect, done, screen):
        """How much of the new picture there is, 0 to 255, at each x of the middle row."""
        surface = full((0, 1, 0), cairo.FORMAT_ARGB32)      # what an earlier frame left
        t.paint(cairo.Context(surface), effect, done, full((1, 1, 1)), screen, t.bounds([LEFT, RIGHT]))
        surface.flush()
        row = 25 * surface.get_stride()
        return [surface.get_data()[row + 4 * x + 3] for x in range(100)]

    def test_it_starts_with_nothing_and_ends_with_all(self):
        for effect in ("fade", "sweep", "circle"):
            for screen in (LEFT, RIGHT):
                self.assertEqual(set(self.drawn(effect, 0, screen)), {0}, effect)
                self.assertEqual(set(self.drawn(effect, 1, screen)), {255}, effect)

    def test_the_movement_goes_on_from_one_screen_to_the_next(self):
        self.assertEqual(set(self.drawn("fade", .5, LEFT)), set(self.drawn("fade", .5, RIGHT)))
        half = self.drawn("sweep", .4, LEFT) + self.drawn("sweep", .4, RIGHT)
        self.assertEqual(half, sorted(half, reverse=True))
        self.assertEqual((half[0], half[-1]), (255, 0))
        circle = self.drawn("circle", .5, LEFT) + self.drawn("circle", .5, RIGHT)
        self.assertEqual((circle[0], circle[100], circle[-1]), (0, 255, 0))
        for a, b in zip(circle, reversed(circle)):
            self.assertAlmostEqual(a, b, delta=2)

    def test_water(self):
        try:
            water = common.load("lumen_water").Water()
        except OSError as e:
            self.skipTest(str(e))
        for old in (None, full((1, 0, 0))):
            seen = {}
            for screen in (LEFT, RIGHT):
                wet, memory = water.screen(full((0, 0, 1)), old), bytearray(100 * 50 * 4)
                for done in (0, .5, 1):
                    water.draw(wet, memory, done, (screen["x"], screen["y"]), t.bounds([LEFT, RIGHT]))
                    seen[screen["x"], done] = bytes(memory)
                self.assertEqual(set(seen[screen["x"], 0]), {0}, "it starts with nothing")
                self.assertEqual(seen[screen["x"], 1], b"\xff\0\0\xff" * 5000, "and ends with all of it")
            self.assertNotIn(seen[0, .5], (seen[0, 0], seen[0, 1]))

    def test_a_picture_fits_as_it_is_told(self):
        import gi
        gi.require_version("GdkPixbuf", "2.0")
        from gi.repository import GdkPixbuf
        pix = GdkPixbuf.Pixbuf.new(GdkPixbuf.Colorspace.RGB, False, 8, 20, 20)
        pix.fill(0xffffffff)

        def white(fit):
            data = t.covering(pix, fit, 100, 50, "000000").get_data()
            return sum(data[4 * i] > 128 for i in range(100 * 50))

        for fit, wanted in ((5, 5000), (4, 5000), (3, 2500), (2, 400), (1, 5000)):
            self.assertAlmostEqual(white(fit), wanted, delta=4, msg=fit)        # its corners are smoothed

    def test_which_effect(self):
        if os.path.exists(store.PATH):
            os.remove(store.PATH)
        self.assertEqual(t.chosen(), "water")
        for word, effect in (("circle", "circle"), ("none", None), ("explosion", None)):
            store.set("look", t.KEY, "string", word)
            self.assertEqual(t.chosen(), effect)

    def screen(self, name="A"):
        out = system.Output(name)
        out.on, out.mode, out.rotation = True, "100x50", "normal"
        return out

    def test_only_what_changes_is_animated(self):
        store.set("look", t.KEY, "string", "fade")
        new, old = {"A": ("/a", 5), "B": ("/b", 5)}, {"A": ("/a", 5), "B": ("/old", 5)}
        with unittest.mock.patch.object(t, "_covered", return_value=None) as asked:
            with t.over("wayland", [self.screen("A"), self.screen("B")], new, old, "000000"):
                pass
            self.assertEqual([s["name"] for s in asked.call_args[0][2]], ["B"])
            asked.reset_mock()
            with t.over("wayland", [self.screen("A")], {"A": ("/a", 5)}, old, "000000"):
                pass
            asked.assert_not_called()

    def test_where_it_cannot_be_drawn_nothing_is_waited_for(self):
        store.set("look", t.KEY, "string", "fade")
        env = {"WAYLAND_DISPLAY": "nothing-7", "XDG_RUNTIME_DIR": HOME, "DISPLAY": ":987"}
        for kind in ("wayland", "x11"):
            changed, start = [], time.monotonic()
            with unittest.mock.patch.dict(os.environ, env):
                with t.over(kind, [self.screen()], {"A": ("/none.png", 5)}, {}, "000000"):
                    changed.append(1)
            self.assertTrue(changed)
            self.assertLess(time.monotonic() - start, 3, kind)


if __name__ == "__main__":
    unittest.main()
