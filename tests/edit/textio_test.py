import os, stat, tempfile, unittest
import stat
from unittest import mock

import lumen_textio as tio


class TextIO(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.TemporaryDirectory()
        self.addCleanup(self.d.cleanup)

    def path(self, data, name="f.txt"):
        p = os.path.join(self.d.name, name)
        with open(p, "wb") as f:
            f.write(data)
        return p

    def test_utf8_comes_back_as_it_was(self):
        p = self.path("¿Qué tal? ñandú 日本語\n".encode())
        text, enc, nl, bom = tio.read_text(p)
        self.assertEqual((text, enc, nl, bom), ("¿Qué tal? ñandú 日本語\n", "utf-8", "\n", False))
        tio.write_text(p, text, enc, nl, bom)
        self.assertEqual(open(p, "rb").read(), "¿Qué tal? ñandú 日本語\n".encode())

    def test_windows_line_ends_and_the_mark_are_kept(self):
        p = self.path(b"\xef\xbb\xbfa\r\nb\r\n")
        text, enc, nl, bom = tio.read_text(p)
        self.assertEqual((text, nl, bom), ("a\nb\n", "\r\n", True))
        text += "c\n"
        tio.write_text(p, text, enc, nl, bom)
        self.assertEqual(open(p, "rb").read(), b"\xef\xbb\xbfa\r\nb\r\nc\r\n")

    def test_what_is_not_utf8_is_read_and_kept_as_latin1(self):
        p = self.path("caf\xe9\n".encode("latin-1"))
        text, enc, nl, bom = tio.read_text(p)
        self.assertEqual((text, enc), ("café\n", "latin-1"))
        tio.write_text(p, text, enc, nl, bom)
        self.assertEqual(open(p, "rb").read(), "caf\xe9\n".encode("latin-1"))

    def test_what_latin1_cannot_hold_is_saved_as_utf8(self):
        p = self.path(b"x\n")
        self.assertEqual(tio.write_text(p, "日本\n", "latin-1"), "utf-8")
        self.assertEqual(open(p, "rb").read(), "日本\n".encode())

    def test_a_save_reaches_the_disk_before_and_after_its_rename(self):
        p = self.path(b"x\n")
        calls, fsync, replace = [], os.fsync, os.replace

        def sync(fd):
            calls.append("directory" if stat.S_ISDIR(os.fstat(fd).st_mode) else "file")
            fsync(fd)

        def rename(*args):
            calls.append("rename")
            replace(*args)
        with mock.patch("os.fsync", sync), mock.patch("os.replace", rename):
            tio.write_text(p, "y\n")
        self.assertEqual(calls, ["file", "rename", "directory"])

    def test_the_mode_and_a_link_are_kept(self):
        p = self.path(b"#!/bin/sh\n", "run.sh")
        os.chmod(p, 0o755)
        link = os.path.join(self.d.name, "link")
        os.symlink(p, link)
        tio.write_text(link, "echo\n")
        self.assertTrue(os.path.islink(link))
        self.assertEqual(stat.S_IMODE(os.stat(p).st_mode), 0o755)
        self.assertEqual(open(p).read(), "echo\n")
        self.assertEqual(os.listdir(self.d.name).count("run.sh.lumen-edit.new"), 0)

    def test_no_other_file_is_taken_for_the_temporary_one(self):
        p = self.path(b"old\n")
        other = self.path(b"mine\n", "f.txt.lumen-edit.new")
        tio.write_text(p, "new\n")
        self.assertEqual(open(other, "rb").read(), b"mine\n")
        self.assertEqual(open(p, "rb").read(), b"new\n")
        os.remove(other)
        target = self.path(b"keep\n", "target")
        os.symlink(target, other)
        tio.write_text(p, "newer\n")
        self.assertEqual(open(target, "rb").read(), b"keep\n")
        self.assertFalse(os.path.islink(p))

    def test_a_private_file_is_never_readable_by_others_while_saved(self):
        p = self.path(b"secret\n")
        os.chmod(p, 0o600)
        seen, real_fsync = [], os.fsync

        def fsync(fd):
            if stat.S_ISREG(os.fstat(fd).st_mode):     # not the directory's, synced after
                seen.append(stat.S_IMODE(os.fstat(fd).st_mode))
            real_fsync(fd)
        old = os.umask(0o022)
        self.addCleanup(os.umask, old)
        os.fsync = fsync
        self.addCleanup(setattr, os, "fsync", real_fsync)
        tio.write_text(p, "secret 2\n")
        self.assertEqual(seen, [0o600])

    def test_a_save_that_fails_leaves_nothing_behind(self):
        p = self.path(b"old\n")
        real = os.replace

        def fail(*_):
            raise OSError("no")
        os.replace = fail
        self.addCleanup(setattr, os, "replace", real)
        self.assertRaises(OSError, tio.write_text, p, "new\n")
        self.assertEqual(os.listdir(self.d.name), ["f.txt"])


if __name__ == "__main__":
    unittest.main()
