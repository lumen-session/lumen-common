import os, shutil, stat, sys, tempfile, unittest
from unittest import mock
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common

ls = common.load("lumen_system")

WPCTL = """PipeWire 'pipewire-0' [1.4.2]
 └─ Clients:
        33. WirePlumber [1.4.2]

Audio
 ├─ Devices:
 │      49. GA106 High Definition Audio Controller [alsa]
 │
 ├─ Sinks:
 │  *   38. Ryzen HD Audio Estéreo                [vol: 0.35]
 │      48. GA106 Estéreo digital (HDMI)          [vol: 0.40 MUTED]
 │
 ├─ Sources:
 │  *   46. Ryzen HD Audio Estéreo                [vol: 1.00]
 │
 └─ Streams:

Video
 ├─ Sinks:
 │      70. nothing [vol: 1.00]
"""

PICOM = """backend = "glx";
shadow = true;
shadow-radius = 10;
corner-radius = 10;
rules = (
  { match = "a"; corner-radius = 0; },

  # ---- Animations: ordinary windows.
  { match = "b";
    animations = (
      { triggers = [ "open" ]; }
    ); }
);
"""

RULE = '{ match = "_LUMEN_GLASS && !_GTK_FRAME_EXTENTS@"; blur-background = true; }'


class Case(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.dir)

    def file(self, name, text):
        os.makedirs(os.path.dirname(os.path.join(self.dir, name)), exist_ok=True)
        path = self.dir + "/" + name
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as f:
            f.write(text)
        return path

    def read(self, path):
        with open(path) as f:
            return f.read()

    def three(self):
        outs = [ls.Output("DP-0"), ls.Output("DP-2")]
        for o, (x, y, mode, turn) in zip(outs, ((0, 102, "1600x900", "left"), (900, 0, "3440x1440", "normal"))):
            o.on, o.x, o.y, o.mode, o.rotation = True, x, y, mode, turn
        return outs

    def test_glass_rule(self):
        path = self.file("picom.conf", PICOM)
        ls.Picom(path).add_glass_rule()
        ls.Picom(path).add_glass_rule()
        text = self.read(path)
        self.assertEqual(text.count(RULE), 1)
        self.assertLess(text.index(RULE), text.index("# ---- Animations"))
        ls.Picom(path).set_animations(False)
        self.assertNotIn("lumen-off", self.read(path).split(RULE)[0])

    def test_glass_rule_at_the_end_of_a_list(self):
        path = self.file("short.conf", 'rules = (\n  { match = "a"; blur-background = false; }\n);\nx = 1;\n')
        ls.Picom(path).add_glass_rule()
        self.assertEqual(self.read(path), 'rules = (\n  { match = "a"; blur-background = false; },\n  %s\n);\nx = 1;\n' % RULE)

    def test_glass_rule_needs_a_list(self):
        path = self.file("plain.conf", "corner-radius = 10;\n")
        ls.Picom(path).add_glass_rule()
        self.assertEqual(self.read(path), "corner-radius = 10;\n")
        ls.Picom(path + ".none").add_glass_rule()
        self.assertFalse(os.path.exists(path + ".none"))

    def test_themerc_opacity(self):
        self.file("t/Lumen-G/openbox-3/themerc", "a: 1\nwindow.opacity: 85\nb: 2\n")
        dirs = [self.dir + "/t"]
        self.assertEqual(ls.themerc_opacity(dirs, "Lumen-G"), 85)
        ls.set_themerc_opacity(dirs, "Lumen-G", 60)
        self.assertEqual(ls.themerc_opacity(dirs, "Lumen-G"), 60)
        self.assertEqual(self.read(dirs[0] + "/Lumen-G/openbox-3/themerc"), "a: 1\nwindow.opacity: 60\nb: 2\n")
        self.assertIsNone(ls.themerc_opacity(dirs, "Missing"))

    def test_a_dropped_screen_sticks_to_a_side(self):
        outs = self.three()
        ls.place(outs, "DP-0", 4500, 30)            # let go to the right of the wide one
        dp0, dp2 = outs
        self.assertEqual((dp2.x, dp0.x), (0, 3440))
        self.assertGreaterEqual(dp0.y, 0)
        ls.place(outs, "DP-0", 1200, -1700)         # and above it
        self.assertEqual((dp0.y, dp2.y), (0, 1600))

    def test_it_lines_up_when_nearly_in_line(self):
        outs = self.three()
        ls.place(outs, "DP-0", -880, 40)            # nearly level with the other's top
        self.assertEqual([(o.x, o.y) for o in outs], [(0, 0), (900, 0)])

    def test_screens_never_overlap_nor_float(self):
        outs = self.three()
        outs[0].rotation = "normal"                 # 1600x900 now, over its neighbour
        ls.settle(outs)
        a, b = outs
        self.assertEqual(a.x + a.size()[0], b.x)

    def test_what_was_changed_of_the_screens(self):
        outs, same = self.three(), self.three()
        self.assertEqual(ls.arrangement(outs), ls.arrangement(same))
        outs[1].rate = "60.00"
        self.assertNotEqual(ls.arrangement(outs), ls.arrangement(same))
        outs[1].on = same[1].on = False             # what one that is off had does not count
        self.assertEqual(ls.arrangement(outs), ls.arrangement(same))

    def test_screens_are_numbered_left_to_right(self):
        outs = self.three()
        outs[0].x, outs[1].x = 3440, 0              # DP-0, listed first, now on the right
        self.assertEqual(ls.numbers(outs), {"DP-2": 1, "DP-0": 2})

    def test_one_picture_over_all_the_screens(self):
        outs = self.three()
        outs[0].x, outs[0].y, outs[1].x, outs[1].y = 0, 102, 900, 0
        size, boxes = ls.span_boxes(outs)
        a, b = outs[0].size(), outs[1].size()
        self.assertEqual(boxes["DP-0"], (0, 102) + a)
        self.assertEqual(boxes["DP-2"], (900, 0) + b)
        self.assertEqual(size, (900 + b[0], max(102 + a[1], b[1])))
        outs[0].on = False       # a monitor that is off takes no part of it
        size, boxes = ls.span_boxes(outs)
        self.assertEqual(boxes, {"DP-2": (0, 0) + b})
        self.assertEqual(size, b)

    def test_the_collection_of_wallpapers(self):
        mine = self.dir + "/walls"
        one = self.file("a/sea.jpg", "one")
        other = self.file("b/sea.jpg", "two")
        first = ls.keep_picture(mine, one)
        self.assertEqual(first, mine + "/sea.jpg")
        self.assertEqual(ls.keep_picture(mine, one), first)          # the same one, once
        self.assertEqual(ls.keep_picture(mine, first), first)        # already there
        second = ls.keep_picture(mine, other)
        self.assertEqual(second, mine + "/sea-2.jpg")
        self.file("walls/notes.txt", "x")
        self.assertEqual(ls.collection(mine), [first, second])
        self.assertEqual(self.read(one), "one")

    def test_the_pins_file(self):
        path = self.file("pins", "# name|icon|command|class\nA|i|a --x|A\nbroken\n")
        self.assertEqual(ls.read_pins(path), [{"name": "A", "icon": "i", "command": "a --x", "class": "A"}])
        ls.write_pins(path, [{"name": "B|b", "icon": "j", "command": "b", "class": "B"}])
        self.assertEqual(self.read(path), "# name|icon|command|class\nB b|j|b|B\n")

    def test_pointer_names_as_xfce_keys_them(self):
        self.assertEqual(ls.device_key("Logitech USB Receiver (Mouse) 2.4G"), "Logitech_USB_Receiver_Mouse_24G")

    def test_sound(self):
        sinks, sources = ls.parse_wpctl(WPCTL)
        self.assertEqual([(s.id, s.default, s.volume, s.muted) for s in sinks],
                         [(38, True, 0.35, False), (48, False, 0.40, True)])
        self.assertEqual(sinks[0].name, "Ryzen HD Audio Estéreo")
        self.assertEqual([s.id for s in sources], [46])

    def test_bluetooth(self):
        self.assertEqual(ls.parse_devices("Device AA:BB:CC:DD:EE:FF WH-1000XM4\nnoise\n"),
                         [("AA:BB:CC:DD:EE:FF", "WH-1000XM4")])
        self.assertEqual(ls.parse_info("Device X\n\tPaired: yes\n\tConnected: no\n"),
                         {"Paired": "yes", "Connected": "no"})

    def test_compositor(self):
        path = self.file("picom.conf", PICOM)
        p = ls.Picom(path)
        self.assertEqual((p.get("corner-radius"), p.get("shadow"), p.get("blur-strength", "6")),
                         ("10", "true", "6"))
        p.set("corner-radius", 16)
        p.set("shadow", False)
        p.set("blur-strength", 3)
        text = self.read(path)
        self.assertIn("corner-radius = 16;", text)
        self.assertIn('{ match = "a"; corner-radius = 0; }', text)
        self.assertIn("shadow = false;", text)
        self.assertLess(text.index("blur-strength = 3;"), text.index("rules ="))
        self.assertTrue(p.animations())
        p.set_animations(False)
        self.assertFalse(ls.Picom(path).animations())
        p.set_animations(True)
        self.assertTrue(ls.Picom(path).animations())
        self.assertIn("triggers", self.read(path))

    def test_themes_and_their_frame(self):
        self.file("t/Lumen-A/openbox-3/themerc",
                  "border.width: 2\nmenu.items.bg.color: #101010\nmenu.items.active.bg.color: #ff0000\n")
        self.file("t/Other/gtk-3.0/gtk.css", "")
        themes = ls.window_themes([self.dir + "/t"])
        self.assertEqual(list(themes), ["Lumen-A"])
        self.assertEqual((themes["Lumen-A"]["bg"], themes["Lumen-A"]["accent"]), ("#101010", "#ff0000"))
        self.assertEqual(ls.themes_with([self.dir + "/t"], "gtk-3.0"), ["Other"])
        ls.set_border_width([self.dir + "/t"], 5)
        self.assertEqual(ls.border_width([self.dir + "/t"], "Lumen-A"), 5)

    def test_startup_programs(self):
        system = self.dir + "/sys"
        mine = self.dir + "/mine"
        self.file("sys/a.desktop", "[Desktop Entry]\nName=Agente\nExec=agent\n")
        self.file("sys/b.desktop", "[Desktop Entry]\nName=Otro\nExec=otro\nHidden=true\n")
        items = ls.autostart_entries([mine, system])
        self.assertEqual([(i.file, i.name, i.enabled) for i in items],
                         [("a.desktop", "Agente", True), ("b.desktop", "Otro", False)])
        ls.set_autostart(items[0], False, mine)
        ls.set_autostart(items[1], True, mine)
        self.assertEqual([i.enabled for i in ls.autostart_entries([mine, system])], [False, True])
        self.assertIn("Exec=agent", self.read(mine + "/a.desktop"))

    def test_a_missing_tool_is_not_an_error(self):
        self.assertIsNone(ls.run(["no-such-tool-here"]))


class Durable(unittest.TestCase):
    def test_a_save_reaches_the_disk_before_and_after_its_rename(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        calls, fsync, replace = [], os.fsync, os.replace

        def sync(fd):
            calls.append("directory" if stat.S_ISDIR(os.fstat(fd).st_mode) else "file")
            fsync(fd)

        def rename(*args):
            calls.append("rename")
            replace(*args)
        with mock.patch("os.fsync", sync), mock.patch("os.replace", rename):
            ls._write(d.name + "/monitors.sh", "x\n")
        self.assertEqual(calls, ["file", "rename", "directory"])


unittest.main()
