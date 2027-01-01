#!/usr/bin/python3 -I
"""lumen-claude-usage --fetch, with Anthropic's answer faked: no network, no real login."""
import io, json, os, sys, tempfile, time, unittest, urllib.request
from importlib.machinery import SourceFileLoader
from importlib.util import module_from_spec, spec_from_loader

sys.dont_write_bytecode = True
TOOL = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "src", "lumen-claude-usage")
loader = SourceFileLoader("tool", TOOL)
tool = module_from_spec(spec_from_loader("tool", loader))
loader.exec_module(tool)

ANSWER = {"five_hour": {"utilization": 19.0, "resets_at": "2027-01-01T04:20:00+00:00"},
          "seven_day": {"utilization": 14.0, "resets_at": "2027-01-07T08:00:00+00:00"}}


class Fetch(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        os.environ["CLAUDE_CONFIG_DIR"] = self.dir.name
        self.file = os.path.join(self.dir.name, "usage")
        self.login(time.time() + 3600)
        self.asked = []
        self.answer = ANSWER

    def login(self, until):
        with open(os.path.join(self.dir.name, ".credentials.json"), "w") as f:
            json.dump({"claudeAiOauth": {"accessToken": "secret-token", "expiresAt": int(until * 1000)}}, f)

    def opener(self, request):
        self.asked.append(request)
        if isinstance(self.answer, Exception):
            raise self.answer
        return io.BytesIO(json.dumps(self.answer).encode())

    def fetch(self):
        tool.fetch(self.file, self.opener)

    def lines(self):
        with open(self.file) as f:
            return f.read().splitlines()

    def test_keeps_what_is_answered(self):
        self.fetch()
        self.assertEqual(self.lines()[1:], ["5 h|19|1798777200", "7 d|14|1799308800"])
        self.assertLess(time.time() - int(self.lines()[0]), 5)
        self.assertEqual(self.asked[0].get_header("Authorization"), "Bearer secret-token")
        self.assertTrue(self.asked[0].full_url.startswith("https://api.anthropic.com/"))
        with open(self.file) as f:
            self.assertNotIn("secret", f.read())

    def test_a_window_not_begun(self):
        self.answer = {"five_hour": {"utilization": 0.0, "resets_at": None}}
        self.fetch()
        self.assertEqual(self.lines()[1:], ["5 h|0|0"])

    def test_asks_seldom(self):
        self.fetch()
        self.fetch()
        self.assertEqual(len(self.asked), 1)

    def test_asks_again_later(self):
        self.fetch()
        old = time.time() - tool.EVERY - 5
        os.utime(self.file + ".asked", (old, old))
        self.fetch()
        self.assertEqual(len(self.asked), 2)

    def test_a_failure_leaves_the_file_and_waits(self):
        with open(self.file, "w") as f:
            f.write("1\n5 h|7|100\n")
        self.answer = OSError("429")
        self.fetch()
        self.fetch()
        self.assertEqual(self.lines(), ["1", "5 h|7|100"])
        self.assertEqual(len(self.asked), 1)

    def test_an_expired_login_is_not_used(self):
        self.login(time.time() - 1)
        self.fetch()
        self.assertEqual(self.asked, [])

    def test_without_a_login(self):
        os.unlink(os.path.join(self.dir.name, ".credentials.json"))
        self.fetch()
        self.assertEqual(self.asked, [])

    def test_odd_answers(self):
        for self.answer in ([], {"five_hour": "x"}, {"five_hour": {"utilization": 1, "resets_at": "soon"}}):
            if os.path.exists(self.file + ".asked"):
                os.unlink(self.file + ".asked")
            self.fetch()
            self.assertFalse(os.path.exists(self.file))

    def test_the_token_follows_no_redirect(self):
        self.assertIsNone(tool.NoRedirect().redirect_request(None, None, 302, "", {}, "https://elsewhere"))


unittest.main()
