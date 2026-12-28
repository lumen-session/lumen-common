"""The lists of what starts: telling X11's one autostart apart, and what lumen-autostart runs in each session."""
import os, shutil, subprocess, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common

common.load("lumen_system")
auto = common.load("lumen_autostart")
RUN = common.ROOT + "/src/lumen-autostart"

OLD = """# Monitor layout
lumen-monitors
xrdb -merge ~/.Xresources
nitrogen --restore &
export THING=1
# without FXAA
__GL_ALLOW_FXAA_USAGE=0 picom -b && lumen-wm --reconfigure
~/.config/lumen/picom-al-volver.sh &
# Settings daemon
lumen-keep lumen-settingsd &
xss-lock -- i3lock -n -c 1b1e24 &

# Tailscale tray icon
tailscale systray --theme=dark:nobg >/dev/null 2>&1 &
lumen-keep lumen-start --daemon &
xcape -e 'Super_L=Control_L|Alt_L|space' &
if [ -x /opt/thing ]; then
    /opt/thing &
fi
(sleep 3; lumen-monitors; nitrogen --restore) &
"""


class Case(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.dir)
        self.lumen = self.dir + "/lumen"
        os.mkdir(self.lumen)

    def file(self, name, text):
        os.makedirs(os.path.dirname(self.dir + "/" + name), exist_ok=True)
        with open(self.dir + "/" + name, "w") as f:
            f.write(text)

    def read(self, name):
        with open(self.lumen + "/" + name) as f:
            return f.read()

    def test_each_line_goes_to_its_list(self):
        parts = auto.split(OLD)
        common_, x11, wayland = (parts[n] for n in (auto.COMMON, auto.X11, auto.WAYLAND))
        for line in ("lumen-keep lumen-settingsd &", "# Tailscale tray icon\ntailscale systray", "lumen-start --daemon &"):
            self.assertIn(line, common_)
            self.assertNotIn(line, x11)
        for line in ("# Monitor layout\nlumen-monitors", "nitrogen --restore &", "# without FXAA\n__GL", "picom-al-volver",
                     "xss-lock", "xcape", "if [ -x /opt/thing ]; then\n    /opt/thing &\nfi\n(sleep 3;"):
            self.assertIn(line, x11)
            self.assertNotIn(line, common_ + wayland)
        self.assertIn("export THING=1", common_)        # each list is a shell of its own
        self.assertIn("export THING=1", x11)
        self.assertIn("lumen-wallpaper --restore", wayland)
        self.assertIn("xrdb -merge", wayland)

    def test_nothing_is_lost(self):
        parts = auto.split(OLD)
        for line in OLD.splitlines():
            self.assertIn(line, parts[auto.COMMON] + parts[auto.X11])
        for text in parts.values():
            self.assertEqual(subprocess.run(["sh", "-n"], input=text, text=True, capture_output=True).stderr, "")

    def test_what_a_line_runs(self):
        for line, ran in (("lumen-keep lumen-power &", ["lumen-power"]), ("(sleep 3; sh /a/monitors.sh) &", ["sh"]),
                          ("A=1 /usr/bin/picom -b >/dev/null 2>&1 && x", ["picom", "x"]), ("echo 'it", None)):
            self.assertEqual(auto.programs(line), ran, line)
        self.assertTrue(auto.needs_x11("sh -c x; picom"))
        self.assertTrue(auto.needs_x11("sh -c '/usr/bin/nvidia-settings --load-config-only'"))
        self.assertFalse(auto.needs_x11("blueman-applet"))

    def test_it_is_written_only_when_asked(self):
        self.file("lumen/autostart", OLD)
        plan = auto.migrate(self.lumen)
        self.assertEqual(sorted(plan), ["autostart", "autostart.wayland", "autostart.x11"])
        self.assertEqual(os.listdir(self.lumen), ["autostart"])
        self.assertEqual(self.read("autostart"), OLD)
        self.assertEqual(auto.migrate(self.lumen, apply=True), plan)
        self.assertEqual({n: self.read(n) for n in plan}, plan)
        self.assertEqual(self.read("autostart.before-split"), OLD)
        self.assertEqual(auto.migrate(self.lumen, apply=True), {}, "once")

    def test_a_list_for_wayland_that_is_there_is_left(self):
        self.file("lumen/autostart", OLD)
        self.file("lumen/autostart.wayland", "mine\n")
        self.assertNotIn("autostart.wayland", auto.migrate(self.lumen, apply=True))
        self.assertEqual(self.read("autostart.wayland"), "mine\n")
        self.assertEqual(auto.migrate(self.dir + "/none", apply=True), {})

    def ran(self, **env):
        r = subprocess.run(["sh", RUN], env={"PATH": "/usr/bin:/bin", "HOME": self.dir, "XDG_CONFIG_HOME": self.dir, **env},
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout.split()

    def test_the_one_autostart_is_x11s(self):
        self.file("lumen/autostart", "echo old\n")
        self.assertEqual(self.ran(DISPLAY=":0"), ["old"])
        self.assertEqual(self.ran(LUMEN_BACKEND="wayland"), [])
        self.assertEqual(self.ran(DISPLAY=":0", WAYLAND_DISPLAY="wayland-0"), [])
        self.file("lumen/autostart.wayland", "echo wl\n")
        self.assertEqual(self.ran(XDG_SESSION_TYPE="wayland"), ["wl"])
        self.assertEqual(self.ran(LUMEN_BACKEND="x11", WAYLAND_DISPLAY="wayland-0"), ["old"])

    def test_the_three(self):
        for name in ("autostart", "autostart.x11", "autostart.wayland"):
            self.file("lumen/" + name, "echo %s\n" % name)
        self.assertEqual(self.ran(), ["autostart.x11", "autostart"])
        self.assertEqual(self.ran(LUMEN_BACKEND="wayland"), ["autostart.wayland", "autostart"])

    def test_openboxs_own_place_still_counts(self):
        self.file("openbox/autostart", "echo box\n")
        self.assertEqual(self.ran(), ["box"])
        self.assertEqual(self.ran(LUMEN_BACKEND="wayland"), [])


unittest.main()
