"""Starts Crawl's web server with what Dungeon Crawl 508 adds to it.

    python dc508/webserver.py crawl-ref/source/webserver

- Players stay signed in when the server restarts.
- One line per game is written down, saying which app or browser opened it.

Crawl's own files stay as they are, so they can be updated freely. If an update
moves what this relies on, the server still runs, says so, and goes without.

Added by Intelligrit for Dungeon Crawl 508. Licensed like Crawl itself: GPL
version 2 or later, see LICENSE.
"""
import datetime, hashlib, json, os, runpy, sys, time


class Hashed(str):
    """A token already turned into its hash. Cookies are never this type, so a
    hash copied out of the saved file cannot be used to sign in."""


def hashed(key):
    token, name = key
    return (token if isinstance(token, Hashed) else Hashed(hashlib.sha256(str(token).encode()).hexdigest()), name)


class SavedTokens(dict):
    """Crawl's table of sign-ins, kept in a file and known only by hash."""

    def __init__(self, path):
        super().__init__()
        self.path = path
        try:
            with open(path) as file:
                for token, name, expires in json.load(file):
                    super().__setitem__((Hashed(token), name), datetime.datetime.fromtimestamp(expires))
        except FileNotFoundError:
            pass
        except (OSError, ValueError, TypeError) as error:
            print(f"sign-ins not loaded, players must sign in again: {error}", flush=True)

    def __contains__(self, key):
        return super().__contains__(hashed(key))

    def __getitem__(self, key):
        return super().__getitem__(hashed(key))

    def __setitem__(self, key, expires):
        super().__setitem__(hashed(key), expires)
        self.save()

    def __delitem__(self, key):
        super().__delitem__(hashed(key))
        self.save()

    def save(self):
        entries = [[token, name, expires.timestamp()] for (token, name), expires in self.items()]
        try:
            with open(os.open(self.path + ".tmp", os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w") as file:
                json.dump(entries, file)
            os.replace(self.path + ".tmp", self.path)
        except OSError as error:
            print(f"sign-ins not saved: {error}", flush=True)


def note(path, name, game, agent):
    try:
        with open(path, "a") as file:
            file.write(json.dumps({"at": int(time.time()), "name": name, "game": game, "agent": agent[:300]}) + "\n")
    except OSError as error:
        print(f"app not noted: {error}", flush=True)


def watch(handler, path):
    start = handler.start_crawl

    def start_crawl(self, game_id):
        before = getattr(self, "process", None)
        result = start(self, game_id)
        try:
            if self.username and self.process and self.process is not before:
                note(path, self.username, game_id, self.request.headers.get("User-Agent", ""))
        except Exception as error:  # A note must never cost anyone their game.
            print(f"app not noted: {type(error).__name__}: {error}", flush=True)
        return result

    handler.start_crawl = start_crawl


def attach(data):
    """Add everything. Returns what could not be added."""
    missing = []
    try:
        from webtiles import auth
        if type(auth.login_tokens) is not dict:
            raise AttributeError("sign-ins are kept another way")
        auth.login_tokens = SavedTokens(os.path.join(data, "login_tokens.json"))
    except (ImportError, AttributeError) as error:
        missing.append(f"staying signed in: {error}")
    try:
        from webtiles.ws_handler import CrawlWebSocket
        watch(CrawlWebSocket, os.path.join(data, "clients.jsonl"))
    except (ImportError, AttributeError) as error:
        missing.append(f"noting apps: {error}")
    return missing


def main():
    folder = os.path.abspath(sys.argv[1])
    sys.path.insert(0, folder)
    for problem in attach(os.environ.get("DC508_DATA", "/data")):
        print(f"not available with this version of Crawl: {problem}", flush=True)
    sys.argv = [os.path.join(folder, "server.py")]
    runpy.run_path(sys.argv[0], run_name="__main__")


if __name__ == "__main__":
    main()
