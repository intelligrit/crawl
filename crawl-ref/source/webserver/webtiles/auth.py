import datetime
import hashlib
import json
import logging
import os
import random
import time

import tornado.ioloop
import tornado.websocket
from tornado.ioloop import IOLoop

from webtiles import config

try:
    from typing import Dict, Tuple
except ImportError:
    pass

# Keyed by a hash of the token, so the saved file cannot be used to log in.
login_tokens = {}  # type: Dict[Tuple[str,str],datetime.datetime]
rand = random.SystemRandom()


def _hash_token(token):
    return hashlib.sha256(str(token).encode('utf-8')).hexdigest()


def load_login_tokens():
    """Bring back the tokens from before a restart, if login_token_file is set."""
    path = config.get('login_token_file')
    if not path or not os.path.exists(path):
        return
    try:
        with open(path) as f:
            for token, username, expires in json.load(f):
                login_tokens[(token, username)] = datetime.datetime.fromtimestamp(expires)
    except (OSError, ValueError, TypeError):
        logging.exception("Could not read login tokens; players must log in again.")


def _save_login_tokens():
    path = config.get('login_token_file')
    if not path:
        return
    entries = [[token, username, time.mktime(expires.timetuple())]
               for (token, username), expires in login_tokens.items()]
    try:
        fd = os.open(path + '.tmp', os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, 'w') as f:
            json.dump(entries, f)
        os.replace(path + '.tmp', path)
    except OSError:
        logging.exception("Could not save login tokens.")


def purge_login_tokens():
    for token in list(login_tokens):
        if datetime.datetime.now() > login_tokens[token]:
            del login_tokens[token]
    _save_login_tokens()


def purge_login_tokens_timeout():
    purge_login_tokens()
    IOLoop.current().add_timeout(time.time() + 60 * 60 * 1000,
                                 purge_login_tokens_timeout)


def log_in_as_user(request, username):
    token = rand.getrandbits(128)
    expires = datetime.datetime.now() + datetime.timedelta(config.get('login_token_lifetime'))
    login_tokens[(_hash_token(token), username)] = expires
    _save_login_tokens()
    cookie = username + "%20" + str(token)
    if not isinstance(request, tornado.websocket.WebSocketHandler):
        request.set_cookie("login", cookie)
    return cookie


def _parse_login_cookie(cookie):
    username, _, token = cookie.partition('%20')
    try:
        token = int(token)
    except ValueError:
        token = None
    return username, token


def check_login_cookie(cookie):
    username, token = _parse_login_cookie(cookie)
    ok = (_hash_token(token), username) in login_tokens
    return username, ok


def forget_login_cookie(cookie):
    username, token = _parse_login_cookie(cookie)
    if (_hash_token(token), username) in login_tokens:
        del login_tokens[(_hash_token(token), username)]
        _save_login_tokens()
