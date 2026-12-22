import importlib, json, os, subprocess, sys, tempfile, unittest
import stat
from unittest import mock


class Store(unittest.TestCase):
    def setUp(self):
        self.home = tempfile.TemporaryDirectory()
        self.addCleanup(self.home.cleanup)
        os.environ["XDG_CONFIG_HOME"] = self.home.name
        import lumen_store
        self.store = importlib.reload(lumen_store)

    def xfconf(self, name, body):
        d = os.path.join(self.home.name, "xfce4", "xfconf", "xfce-perchannel-xml")
        os.makedirs(d, exist_ok=True)
        with open(os.path.join(d, name + ".xml"), "w") as f:
            f.write('<?xml version="1.1"?><channel name="%s" version="1.0">%s</channel>' % (name, body))

    def test_set_and_get_as_xfconf_printed_them(self):
        s = self.store
        s.set("xsettings", "/Gtk/FontName", "string", "Sansation 10")
        s.set("keyboards", "/Default/Numlock", "bool", True)
        s.set("pointers", "/Mouse/Acceleration", "double", 5.5)
        s.set("keyboards", "/Default/KeyRepeat/Delay", "int", "300")
        self.assertEqual(s.get("xsettings", "/Gtk/FontName"), "Sansation 10")
        self.assertEqual(s.get("keyboards", "/Default/Numlock"), "true")
        self.assertEqual(s.get("pointers", "/Mouse/Acceleration"), "5.5")
        self.assertEqual(s.values("keyboards")["/Default/KeyRepeat/Delay"], 300)
        self.assertEqual(s.get("keyboards", "/nothing", "x"), "x")

    def test_what_xfce_kept_is_taken_over_once(self):
        self.xfconf("xsettings", '<property name="Net" type="empty"><property name="ThemeName" type="string" '
                    'value="Yaru-dark"/><property name="DoubleClickTime" type="empty"/></property>'
                    '<property name="Gtk" type="empty"><property name="CursorThemeSize" type="int" value="20"/></property>')
        self.xfconf("xfce4-power-manager", '<property name="xfce4-power-manager" type="empty">'
                    '<property name="blank-on-ac" type="int" value="5"/></property>')
        s = self.store
        self.assertEqual(s.get("xsettings", "/Net/ThemeName"), "Yaru-dark")
        self.assertEqual(s.values("xsettings")["/Gtk/CursorThemeSize"], 20)
        self.assertNotIn("/Net/DoubleClickTime", s.values("xsettings"))
        self.assertEqual(s.get("power", "/blank-on-ac"), "5")
        s.set("xsettings", "/Net/ThemeName", "string", "Adwaita")
        os.remove(os.path.join(self.home.name, "xfce4", "xfconf", "xfce-perchannel-xml", "xsettings.xml"))
        self.assertEqual(s.get("xsettings", "/Net/ThemeName"), "Adwaita")    # not taken over again

    def test_a_broken_file_is_no_reason_to_fail(self):
        os.makedirs(os.path.dirname(self.store.PATH))
        with open(self.store.PATH, "w") as f:
            f.write("{not json")
        self.assertEqual(self.store.get("xsettings", "/Gtk/FontName", "Sans 10"), "Sans 10")
        self.store.set("xsettings", "/Gtk/FontName", "string", "A 9")
        with open(self.store.PATH) as f:
            self.assertEqual(json.load(f)["xsettings"]["/Gtk/FontName"], "A 9")

    def test_a_broken_file_is_kept_aside_before_it_is_written_over(self):
        os.makedirs(os.path.dirname(self.store.PATH))
        for n, broken in enumerate(('{"power": {"/blank-on-ac": 7},}', '["not", "settings"]'), 1):
            with open(self.store.PATH, "w") as f:
                f.write(broken)
            self.store.set("xsettings", "/Gtk/FontName", "string", "A %d" % n)
            with open("%s.broken-%d" % (self.store.PATH, n)) as f:
                self.assertEqual(f.read(), broken)
        self.store.set("xsettings", "/Gtk/FontName", "string", "B")      # a good one needs no copy
        self.assertFalse(os.path.exists(self.store.PATH + ".broken-3"))

    def test_a_save_reaches_the_disk_before_and_after_its_rename(self):
        calls, fsync, replace = [], os.fsync, os.replace

        def sync(fd):
            calls.append("directory" if stat.S_ISDIR(os.fstat(fd).st_mode) else "file")
            fsync(fd)

        def rename(*args):
            calls.append("rename")
            replace(*args)
        with mock.patch("os.fsync", sync), mock.patch("os.replace", rename):
            self.store.set("power", "/a", "int", 1)
        self.assertEqual(calls, ["file", "rename", "directory"])

    def test_the_mode_of_the_file_is_kept(self):
        self.store.set("power", "/a", "int", 1)
        os.chmod(self.store.PATH, 0o640)
        self.store.set("power", "/b", "int", 2)
        self.assertEqual(os.stat(self.store.PATH).st_mode & 0o7777, 0o640)

    def test_programs_that_write_at_once_lose_nothing(self):
        self.xfconf("xfce4-power-manager", '<property name="xfce4-power-manager" type="empty">'
                    '<property name="blank-on-ac" type="int" value="5"/></property>')
        code = ("import sys, lumen_store as s\n"
                "s.values(('xsettings', 'keyboards', 'pointers', 'power')[int(sys.argv[1]) % 4])\n"
                "for i in range(40): s.set('power', '/w%s-%d' % (sys.argv[1], i), 'int', i)\n")
        env = dict(os.environ, PYTHONPATH=os.path.dirname(self.store.__file__))
        writers = [subprocess.Popen([sys.executable, "-B", "-c", code, str(n)], env=env,
                                    stderr=subprocess.PIPE, text=True) for n in range(8)]
        errors = [w.communicate(timeout=120)[1] for w in writers]
        self.assertEqual([e[-300:] for e in errors if e], [])
        values = self.store.values("power")
        self.assertEqual(len([k for k in values if k.startswith("/w")]), 320)
        self.assertEqual(values["/blank-on-ac"], 5)


if __name__ == "__main__":
    unittest.main()
