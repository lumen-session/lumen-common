"""The two sessions' own ways with monitors and wallpapers, and that neither touches the other's files."""
import json, os, shutil, sys, tempfile, unittest, unittest.mock
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common

HOME = tempfile.mkdtemp()
os.environ.update(HOME=HOME, XDG_CONFIG_HOME=HOME + "/c", XDG_DATA_HOME=HOME + "/d", XDG_RUNTIME_DIR=HOME + "/r",
                  PATH=HOME + "/bin:/usr/bin:/bin", WAYLAND_DISPLAY="wayland-7")
os.environ.pop("LUMEN_BACKEND", None)
common.load("lumen_system")
common.load("lumen_wl")
session = common.load("lumen_session")
x11, wayland = common.load("lumen_session_x11"), common.load("lumen_session_wayland")

XRANDR = """Screen 0: minimum 8 x 8, current 5240 x 1706, maximum 32767 x 32767
DP-0 connected 900x1600+0+102 left (normal left inverted right x axis y axis) 443mm x 249mm
   1600x900      60.00*+
   1280x720      60.00    59.94
DP-1 disconnected (normal left inverted right x axis y axis)
DP-2 connected primary 3440x1440+900+0 (normal left inverted right x axis y axis) 797mm x 333mm
   3440x1440     74.98*+  59.97
   2560x1440     59.95
HDMI-0 connected (normal left inverted right x axis y axis)
   1920x1080     60.00 +
"""

def head(name, x, serial=None, **more):
    return dict({"name": name, "make": serial and "Acme", "model": serial and "One", "serial": serial, "enabled": True,
                 "position": {"x": x, "y": 0}, "transform": "normal", "scale": 1.0,
                 "modes": [{"width": 1920, "height": 1080, "refresh": 59.951, "preferred": True, "current": True},
                           {"width": 1920, "height": 1080, "refresh": 74.973, "preferred": False, "current": False},
                           {"width": 1280, "height": 720, "refresh": 60.0, "preferred": False, "current": False}]},
                **more)


class Case(unittest.TestCase):
    def setUp(self):
        for d in ("c/lumen", "c/nitrogen", "d", "r", "bin"):
            os.makedirs(HOME + "/" + d)
        self.addCleanup(self.clean)
        self.dir = HOME

    def clean(self):
        for name in os.listdir(HOME):
            path = HOME + "/" + name
            shutil.rmtree(path) if os.path.isdir(path) else os.remove(path)

    def file(self, name, text, mode=0o644):
        path = HOME + "/" + name
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as f:
            f.write(text)
        os.chmod(path, mode)
        return path

    def read(self, path):
        with open(path) as f:
            return f.read()

    def program(self, name, body):
        self.file("bin/" + name, "#!/bin/sh\necho \"%s $*\" >>%s/calls\n%s\n" % (name, HOME, body), 0o755)

    def calls(self):
        return self.read(HOME + "/calls") if os.path.exists(HOME + "/calls") else ""

    # ---- which one

    def test_which_session_it_is(self):
        self.assertEqual(session.kind({"DISPLAY": ":0"}), "x11")
        self.assertEqual(session.kind({"DISPLAY": ":0", "XDG_SESSION_TYPE": "x11"}), "x11")
        self.assertEqual(session.kind({"DISPLAY": ":0", "WAYLAND_DISPLAY": "wayland-0"}), "wayland")
        self.assertEqual(session.kind({"XDG_SESSION_TYPE": "wayland"}), "wayland")
        self.assertEqual(session.kind({"LUMEN_BACKEND": "x11", "WAYLAND_DISPLAY": "wayland-0"}), "x11")
        self.assertEqual(session.kind({"LUMEN_BACKEND": "wayland"}), "wayland")

    def test_both_have_the_same_names(self):
        for name in ("TOOLS CAN SPAN outputs apply keep pictures recorded show restore under_pointer keyboard_layout "
                     "set_keyboard_layout desktops set_desktops go_to_desktop reread_desktop_names").split():
            self.assertTrue(hasattr(x11, name) and hasattr(wayland, name), name)
        self.assertNotEqual(x11.SPAN, wayland.SPAN)

    # ---- X11

    def test_xrandr(self):
        outs = x11.parse_xrandr(XRANDR)
        self.assertEqual([o.name for o in outs], ["DP-0", "DP-2", "HDMI-0"])
        dp0, dp2, hdmi = outs
        self.assertEqual((dp0.on, dp0.x, dp0.y, dp0.rotation, dp0.mode, dp0.rate, dp0.primary),
                         (True, 0, 102, "left", "1600x900", "60.00", False))
        self.assertEqual((dp2.primary, dp2.mode, dp2.rate, dp2.rotation), (True, "3440x1440", "74.98", "normal"))
        self.assertEqual(dp2.modes["3440x1440"], ["74.98", "59.97"])
        self.assertEqual((hdmi.on, hdmi.mode), (False, "1920x1080"))
        self.assertEqual(dp0.size(), (900, 1600))
        cmd = x11.xrandr_command(outs)
        self.assertEqual(cmd[:2], ["xrandr", "--output"])
        text = " ".join(cmd)
        self.assertIn("--output DP-0 --mode 1600x900 --rate 60.00 --rotate left --pos 0x102", text)
        self.assertIn("--output DP-2 --mode 3440x1440 --rate 74.98 --rotate normal --pos 900x0 --primary", text)
        self.assertIn("--output HDMI-0 --off", text)

    def test_wallpaper_tools_number_screens_as_xinerama_does(self):
        """Seen on three monitors: `xrandr --listmonitors` had the two side ones the other way round."""
        outs = x11.parse_xrandr(XRANDR)[:2]
        outs[0].x, outs[0].y, outs[1].x, outs[1].y = 0, 158, 900, 0
        text = ("XINERAMA version 1.1 opcode: 140\n  head #0: 3440x1440 @ 900,0\n"
                "  head #1: 900x1600 @ 0,158\n  head #2: 900x1600 @ 4340,179\n")
        heads = x11.parse_heads(text)
        self.assertEqual(heads, [(900, 0), (0, 158), (4340, 179)])
        self.assertEqual(x11.head_numbers(outs, heads), {"DP-2": 0, "DP-0": 1})
        outs[0].on = False
        self.assertEqual(x11.head_numbers(outs, heads), {"DP-2": 0})

    def test_monitor_numbers(self):
        text = ("Monitors: 2\n 0: +*DP-2 3440/797x1440/333+900+0  DP-2\n"
                " 1: +DP-0 900/249x1600/443+0+102  DP-0\n")
        self.assertEqual(x11.parse_monitors(text), {"DP-2": 0, "DP-0": 1})

    def test_saved_wallpapers(self):
        text = "[xin_0]\nfile=/a b.jpg\nmode=5\nbgcolor=#000000\n\n[xin_1]\nfile=/c.png\nmode=2\n"
        self.assertEqual(x11.parse_wallpapers(text), {0: ("/a b.jpg", 5), 1: ("/c.png", 2)})
        self.assertEqual(x11.parse_wallpapers("[:0.0]\nfile=/old.png\nmode=4\n"), {0: ("/old.png", 4)})
        self.assertEqual(x11.parse_wallpapers("[xin_0]\nfile=/a.png\nmode=5\n\n[:0.0]\nfile=/old.png\nmode=4\n"),
                         {0: ("/a.png", 5)})

    def test_the_screen_layout_is_kept_for_the_next_session(self):
        start = self.file("autostart", "lumen-monitors\nnitrogen --restore &\nxfsettingsd &\n")
        script = self.dir + "/monitors.sh"
        cmd = ["xrandr", "--output", "DP-2", "--primary", "--output", "DP-9", "--off"]
        x11.keep_layout(cmd, script, start)
        x11.keep_layout(cmd, script, start)
        lines = self.read(start).splitlines()
        self.assertEqual(lines[:3], ["lumen-monitors", "nitrogen --restore &", "xfsettingsd &"])
        self.assertEqual(lines[3:], ["(sleep 3; sh %s) &" % script])
        text = self.read(script)
        self.assertIn("xrandr --output DP-2 --primary", text)
        self.assertIn('grep -q "^DP-2 connected" || exit 0', text)
        self.assertNotIn('"^DP-9 connected"', text)

    def test_no_main_screen_and_no_leftover_transform(self):
        outs = x11.parse_xrandr(XRANDR)[:1]
        text = " ".join(x11.xrandr_command(outs))
        self.assertIn("--transform none", text)
        self.assertIn("--noprimary", text)

    def test_with_a_list_for_x11_the_layout_goes_there(self):
        self.file("c/lumen/autostart", "both\n")
        x11.keep(x11.parse_xrandr(XRANDR))
        self.assertIn("monitors.sh", self.read(HOME + "/c/lumen/autostart"))
        self.file("c/lumen/autostart", "both\n")
        self.file("c/lumen/autostart.x11", "mine\n")
        x11.keep(x11.parse_xrandr(XRANDR))
        self.assertEqual(self.read(HOME + "/c/lumen/autostart"), "both\n")
        self.assertIn("monitors.sh", self.read(HOME + "/c/lumen/autostart.x11"))

    def test_nitrogen_is_told_the_monitors_number(self):
        self.addCleanup(unittest.mock.patch.stopall)
        unittest.mock.patch.object(x11.os.path, "isfile", lambda path: "none" not in path).start()
        self.program("nitrogen", "")
        self.program("xdpyinfo", "printf '  head #0: 3440x1440 @ 900,0\\n  head #1: 900x1600 @ 0,102\\n'")
        outs = x11.parse_xrandr(XRANDR)
        self.assertIsNone(x11.show(outs, {"DP-0": ("/a b.png", 3)}))
        self.assertIn("nitrogen --set-zoom --save --head=1 /a b.png\n", self.calls())
        self.program("nitrogen", "echo no room >&2; exit 1")
        self.assertEqual(x11.show(outs, {"DP-0": ("/a b.png", 3)}), "no room")

    # ---- Wayland

    def test_randr(self):
        outs = wayland.parse_randr(json.dumps([
            head("DP-1", 0, "A1", transform="90"), head("DP-2", 1080, "B2", scale=1.5),
            head("DP-3", 0, enabled=False, position=None)]))
        a, b, c = outs
        self.assertEqual((a.on, a.x, a.rotation, a.mode, a.rate, a.id), (True, 0, "left", "1920x1080", "59.951", "Acme/One/A1"))
        self.assertEqual(a.modes, {"1920x1080": ["59.951", "74.973"], "1280x720": ["60.000"]})
        self.assertEqual((a.size(), b.size()), ((1080, 1920), (1280, 720)))
        self.assertEqual((c.on, c.id), (False, "DP-3"))
        a.rate, b.rotation = "74.973", "right"
        self.assertEqual(" ".join(wayland.randr_command(outs)),
                         "wlr-randr --output DP-1 --on --mode 1920x1080@74.973Hz --transform 90 --pos 0,0 "
                         "--output DP-2 --on --mode 1920x1080@59.951Hz --transform 270 --pos 1080,0 --output DP-3 --off")
        self.assertEqual(wayland.parse_randr("compositor doesn't support it"), [])

    def test_a_mirrored_picture_stays_so(self):
        for turn in ("flipped", "flipped-90", "flipped-180", "flipped-270"):
            out, = wayland.parse_randr(json.dumps([head("DP-1", 0, transform=turn)]))
            self.assertIn("--transform %s --pos" % turn, " ".join(wayland.randr_command([out])))

    def test_twins_are_told_by_their_connector(self):
        a, b = wayland.parse_randr(json.dumps([head("DP-1", 0, "S"), head("DP-2", 1920, "S")]))
        self.assertEqual((a.id, b.id), ("DP-1", "DP-2"))

    def swaybg(self):
        """One that stays, as the real one."""
        self.file("swaybg.c", """#include <stdio.h>
#include <unistd.h>
int main(int c, char **v) { FILE *f = fopen("%s/calls", "a"); for (int i = 0; i < c; ++i) fprintf(f, "%%s|", v[i]);
fputs("\\n", f); fclose(f); if (access("%s/broken", F_OK) == 0) return 3;
if (access("%s/unread", F_OK) == 0) fprintf(stderr, "[main.c:610] Failed to load image: %%s\\n", v[c - 1]);
for (;;) pause(); }""" % (HOME, HOME, HOME))
        self.assertEqual(os.system("cc -o %s/bin/swaybg %s/swaybg.c" % (HOME, HOME)), 0)
        self.addCleanup(self.end)

    def end(self):
        for pid in wayland._backgrounds():
            os.kill(pid, 9)

    @unittest.skipUnless(shutil.which("cc"), "needs a C compiler")
    def test_the_wallpaper(self):
        self.swaybg()
        one, two = self.file("one.png", ""), self.file("two.png", "")
        outs = wayland.parse_randr(json.dumps([head("DP-1", 0, "A1"), head("DP-2", 1920, "B2")]))
        self.assertIsNone(wayland.show(outs, {"DP-1": (one, 5), "DP-2": (two, 2)}))
        first = wayland._backgrounds()
        self.assertEqual(len(first), 1)
        self.assertEqual(wayland.pictures(outs), {"DP-1": (one, 5), "DP-2": (two, 2)})
        self.assertIn("|-o|DP-1|-c|303030|-m|fill|-i|%s|-o|DP-2|-c|303030|-m|center|-i|%s|" % (one, two), self.calls())
        self.assertIsNone(wayland.show(outs, {"DP-2": (one, 1)}))       # the other keeps its own
        second = wayland._backgrounds()
        self.assertEqual(len(second), 1, "only one shows")
        self.assertNotEqual(first, second)
        self.assertEqual(wayland.pictures(outs), {"DP-1": (one, 5), "DP-2": (one, 1)})
        self.assertEqual(sorted(wayland.recorded()), [one, one])
        # the monitors are known when they change connectors
        other = wayland.parse_randr(json.dumps([head("DP-2", 0, "A1"), head("DP-1", 1920, "B2")]))
        self.assertEqual(wayland.pictures(other), {"DP-2": (one, 5), "DP-1": (one, 1)})
        # one that cannot be shown leaves what there is
        self.file("broken", "")
        self.assertEqual(wayland.show(outs, {"DP-1": (two, 5)}), "swaybg: 3")
        self.assertEqual(wayland._backgrounds(), second)
        self.assertEqual(wayland.pictures(outs)["DP-1"], (one, 5))
        os.remove(HOME + "/broken")
        self.file("unread", "")         # swaybg goes on, in grey
        self.assertEqual(wayland.show(outs, {"DP-2": (two, 5)}), two)
        self.assertEqual(wayland._backgrounds(), second)
        self.assertEqual(wayland.pictures(outs)["DP-2"], (one, 1))
        os.remove(HOME + "/unread")
        # at login, also with a picture that is gone and without wlr-randr
        self.end()
        os.remove(two)
        self.assertIsNone(wayland.restore())
        self.assertIn("|-o|DP-1|", self.calls().splitlines()[-1])
        # none of it X11's
        self.assertEqual(os.listdir(HOME + "/c/nitrogen"), [])
        self.assertEqual(os.listdir(HOME + "/c/lumen"), ["wallpaper-wayland.json"])

    @unittest.skipUnless(shutil.which("cc"), "needs a C compiler")
    def test_what_another_program_shows_stays_on_the_other_monitors(self):
        self.swaybg()
        import subprocess
        one, two = self.file("one.png", ""), self.file("two.png", "")
        outs = wayland.parse_randr(json.dumps([head("DP-1", 0, "A1"), head("DP-2", 1920, "B2")]))
        theirs = subprocess.Popen([HOME + "/bin/swaybg", "-o", "DP-1", "-c", "303030", "-m", "fit", "-i", one,
                                   "-o", "DP-2", "-c", "303030"])
        self.addCleanup(theirs.wait)
        self.addCleanup(theirs.kill)
        while not self.calls():
            pass
        self.assertEqual(wayland.pictures(outs), {"DP-1": (one, 3)})
        self.assertIsNone(wayland.show(outs, {"DP-2": (two, 5)}))
        self.assertEqual(wayland.pictures(outs), {"DP-1": (one, 3), "DP-2": (two, 5)})
        self.assertEqual(sorted(wayland.recorded()), [one, two])

    def test_a_monitor_that_went_does_not_stop_the_others(self):
        outs = wayland.parse_randr(json.dumps([head("DP-1", 0, "A1"), head("DP-2", 1920, "B2")]))
        self.file("now", json.dumps([head("DP-1", 0, "A1", enabled=False)]))
        self.program("wlr-randr", '[ "$1" != --json ] || cat %s/now' % HOME)
        self.assertTrue(wayland.apply(outs))
        self.assertIn("--output DP-1 --on", self.calls())
        self.assertNotIn("DP-2", self.calls())
        outs[0].on = False              # the only one there is left
        self.assertFalse(wayland.apply(outs))
        self.assertNotIn("--off", self.calls())
        self.file("now", "[]")
        self.assertFalse(wayland.apply(outs))

    def test_one_without_modes_can_be_turned_on(self):
        out, = wayland.parse_randr(json.dumps([head("DP-1", 0, enabled=False, modes=[])]))
        out.on = True
        self.assertEqual(out.size(), (1280, 720))
        self.assertEqual(" ".join(wayland.randr_command([out])),
                         "wlr-randr --output DP-1 --on --transform normal --pos 0,0")

    @unittest.skipUnless(shutil.which("cc"), "needs a C compiler")
    def test_another_sessions_wallpaper_is_left(self):
        self.swaybg()
        import subprocess
        env = dict(os.environ, WAYLAND_DISPLAY="wayland-8")
        theirs = subprocess.Popen([HOME + "/bin/swaybg"], env=env)
        self.addCleanup(theirs.wait)
        self.addCleanup(theirs.kill)
        self.assertIsNone(wayland.restore())
        self.assertIsNone(theirs.poll())

    def test_a_record_that_is_no_good(self):
        for text in ("", "[]", "{", "[1]", '{"a": 3, "b": {"picture": 4}}'):
            self.file("c/lumen/wallpaper-wayland.json", text)
            self.assertEqual(wayland.recorded(), [], text)

    def test_what_is_recorded_of_one_picture_across_the_screens(self):
        self.file("d/lumen-wm/span/source", "/sea.jpg\n")
        self.file("c/nitrogen/bg-saved.cfg", "[xin_0]\nfile=%s/d/lumen-wm/span/DP-0-1.png\nmode=5\n" % HOME)
        self.assertIn("/sea.jpg", x11.recorded())
        self.file("c/nitrogen/bg-saved.cfg", "[xin_0]\nfile=/other.png\nmode=5\n")
        self.assertEqual(x11.recorded(), ["/other.png"])


unittest.main()
