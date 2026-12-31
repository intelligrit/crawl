"""python -m unittest discover dc508 -- checks our additions against this Crawl."""
import datetime, json, os, stat, sys, tempfile, unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "crawl-ref/source/webserver")]
import webserver
from webtiles import auth, config, ws_handler


class Adapter(unittest.TestCase):
    def setUp(self):
        self.data = tempfile.TemporaryDirectory()
        self.addCleanup(self.data.cleanup)
        self.file = Path(self.data.name, "login_tokens.json")
        for owner, name in ((auth, "login_tokens"), (ws_handler.CrawlWebSocket, "start_crawl")):
            self.addCleanup(setattr, owner, name, getattr(owner, name))
        auth.login_tokens = {}
        config.set("login_token_lifetime", 7)

    def restart(self):
        auth.login_tokens = {}
        self.assertEqual(webserver.attach(self.data.name), [])

    def sign_in(self, name="Ann"):
        class Page:
            def set_cookie(self, *_): pass
        return auth.log_in_as_user(Page(), name)

    def test_everything_still_fits_this_crawl(self):
        self.restart()

    def test_sign_in_outlives_a_restart(self):
        self.restart()
        cookie = self.sign_in()
        self.restart()
        self.assertEqual(auth.check_login_cookie(cookie), ("Ann", True))
        self.assertEqual(auth.check_login_cookie(cookie.replace("Ann", "Bob")), ("Bob", False))

    def test_signing_out_outlives_a_restart(self):
        self.restart()
        cookie = self.sign_in()
        auth.forget_login_cookie(cookie)
        self.restart()
        self.assertFalse(auth.check_login_cookie(cookie)[1])

    def test_old_sign_ins_end(self):
        self.restart()
        old, new = self.sign_in("Old"), self.sign_in("New")
        for key in list(auth.login_tokens):
            if key[1] == "Old":
                auth.login_tokens[key] = datetime.datetime.now() - datetime.timedelta(1)
        auth.purge_login_tokens()
        self.restart()
        self.assertFalse(auth.check_login_cookie(old)[1])
        self.assertTrue(auth.check_login_cookie(new)[1])

    def test_the_file_cannot_be_used_to_sign_in(self):
        self.restart()
        cookie = self.sign_in()
        (token, name, _), = json.loads(self.file.read_text())
        self.assertNotIn(cookie.split("%20")[1], self.file.read_text())
        self.assertFalse(auth.check_login_cookie(f"{name}%20{token}")[1])
        self.assertNotIn((token, name), auth.login_tokens)
        self.assertEqual(stat.S_IMODE(os.stat(self.file).st_mode), 0o600)

    def test_a_broken_file_only_costs_a_sign_in(self):
        self.file.write_text("nonsense")
        self.restart()
        self.assertTrue(auth.check_login_cookie(self.sign_in())[1])

    def test_notes_the_app_once_and_never_stops_a_game(self):
        class Socket:
            username, process = "Ann", None
            class request: headers = {"User-Agent": "DungeonCrawl508/1 (iOS)"}
            def start_crawl(self, game): self.process = self.process or object(); return "started"
        path = Path(self.data.name, "clients.jsonl")
        webserver.watch(Socket, str(path))
        socket = Socket()
        self.assertEqual((socket.start_crawl("a"), socket.start_crawl("a")), ("started", "started"))
        self.assertEqual([json.loads(line)["agent"] for line in path.read_text().splitlines()], ["DungeonCrawl508/1 (iOS)"])
        webserver.watch(Socket, "/nowhere/file")
        self.assertEqual(Socket().start_crawl("a"), "started")


if __name__ == "__main__":
    unittest.main()
