"""The spinner of a button and what is done apart. It needs a display."""
import os, sys, time, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common
import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk
busy = common.load("lumen_busy")


def spin(until, limit=5):
    end = time.time() + limit
    while not until() and time.time() < end:
        while Gtk.events_pending():
            Gtk.main_iteration()
        time.sleep(0.01)


@unittest.skipUnless(Gtk.init_check([])[0], "there is no display")
class Case(unittest.TestCase):
    def setUp(self):
        self.window, row = Gtk.Window(), Gtk.ButtonBox()
        self.button, self.other = Gtk.Button(label="Some words"), Gtk.Button(label="Other")
        for b in (self.other, self.button):
            row.add(b)
        self.window.add(row)
        self.window.show_all()
        self.button.grab_focus()
        spin(lambda: False, 0.3)
        self.addCleanup(self.window.destroy)

    def test_it_spins_and_comes_back_as_it_was(self):
        size, done = self.window.get_size(), []
        busy.apart(lambda: time.sleep(0.5) or 7, lambda *a: done.append(a), self.button)
        self.assertFalse(self.button.get_sensitive())
        spin(lambda: isinstance(self.button.get_child(), Gtk.Spinner))
        self.assertIsInstance(self.button.get_child(), Gtk.Spinner)
        self.assertEqual(self.window.get_size(), size)
        spin(lambda: done)
        self.assertEqual(done, [(7, None)])
        self.assertTrue(self.button.get_sensitive())
        self.assertEqual(self.button.get_label(), "Some words")
        self.assertIs(self.window.get_focus(), self.button)
        self.assertEqual(self.window.get_size(), size)

    def test_what_is_quick_shows_none(self):
        done = []
        busy.apart(lambda: 1, lambda *a: done.append(isinstance(self.button.get_child(), Gtk.Spinner)), self.button)
        spin(lambda: done)
        self.assertEqual(done, [False])

    def test_an_error_is_told(self):
        done = []
        busy.apart(lambda: 1 / 0, lambda result, error: done.append(type(error)), self.button)
        spin(lambda: done)
        self.assertEqual(done, [ZeroDivisionError])
        self.assertTrue(self.button.get_sensitive())

    def test_the_button_goes_meanwhile(self):
        done = []
        busy.apart(lambda: time.sleep(0.3), lambda *a: done.append(a), self.button)
        self.button.destroy()
        spin(lambda: done)
        self.assertEqual(len(done), 1)


if __name__ == "__main__":
    unittest.main()
