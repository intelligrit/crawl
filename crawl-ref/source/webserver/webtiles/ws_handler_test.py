import asyncio
import json
import zlib
from unittest import mock

from tornado.iostream import StreamBufferFullError

from webtiles import process_handler
from webtiles import ws_handler


def make_socket(compressed=True, in_lobby=False, admin=False):
    socket = object.__new__(ws_handler.CrawlWebSocket)
    socket.ws_connection = mock.Mock(client_terminated=False)
    socket.write_message = mock.Mock()
    socket.is_in_lobby = lambda: in_lobby
    socket.is_admin = lambda: admin
    socket.logger = mock.Mock()
    socket._compressobj = None
    socket.message_queue = []
    socket.deflate = compressed
    socket.total_message_bytes = 0
    socket.compressed_bytes_sent = 0
    socket.uncompressed_bytes_sent = 0
    socket.failed_messages = 0
    return socket


def received(socket):
    inflater = zlib.decompressobj(-zlib.MAX_WBITS)
    messages = []
    for call in socket.write_message.call_args_list:
        frame, = call.args
        assert call.kwargs["binary"] == socket.deflate
        if socket.deflate:
            frame = inflater.decompress(frame + b"\x00\x00\xff\xff")
        messages.extend(json.loads(frame)["msgs"])
    return messages


def test_shared_frames_between_private_streams():
    first, second, plain = make_socket(), make_socket(), make_socket(False)
    text = "A long enough message to cause deflate backreferences" * 10
    for index, sock in enumerate([first, second, plain]):
        sock.send_message("private", text=text, index=index)

    batches = {}
    for sock in [first, second, plain]:
        sock.queue_message("shared", text=text)
        sock.flush_messages(batches)
        sock.send_message("after", text=text)

    assert len(batches) == 2
    for index, sock in enumerate([first, second, plain]):
        assert received(sock) == [
            {"msg": "private", "text": text, "index": index},
            {"msg": "shared", "text": text},
            {"msg": "after", "text": text},
        ]


def test_lobby_visibility_and_pending_private_messages(monkeypatch):
    public = make_socket(in_lobby=True)
    anon = make_socket(in_lobby=True)
    admin = make_socket(in_lobby=True, admin=True)
    playing = make_socket()
    public.queue_message("login_success", username="one")
    games = [mock.Mock(), mock.Mock()]
    for index, game in enumerate(games):
        game.lobby_entry.return_value = {"id": index}
        game.account_restricted.return_value = bool(index)
    monkeypatch.setattr(ws_handler, "game_lobby_cache", set(games))
    monkeypatch.setattr(ws_handler, "sockets", [public, admin, playing, anon])
    ws_handler.do_lobby_updates()

    visible = {"msg": "lobby_entry", "id": 0}
    assert received(public) == [{"msg": "login_success", "username": "one"}, visible]
    assert received(anon) == [visible]
    assert sorted(m["id"] for m in received(admin)) == [0, 1]
    assert received(playing) == []
    for game in games:
        game.lobby_entry.assert_called_once()
    public.queue_message("html")
    ws_handler.do_lobby_updates()
    assert received(public)[-1] == {"msg": "html"}


def test_slow_client_does_not_interrupt_broadcast():
    slow, fast = make_socket(), make_socket()
    slow.write_message.side_effect = StreamBufferFullError()
    batches = {}
    for sock in [slow, fast]:
        sock.queue_message("update_spectators", count=2)
        sock.flush_messages(batches)
    slow.ws_connection._abort.assert_called_once()
    assert received(fast) == [{"msg": "update_spectators", "count": 2}]


def test_status_update_during_write_schedules_one_more_snapshot(monkeypatch):
    loop = mock.Mock()
    writes = []

    async def write():
        writes.append(True)
        if len(writes) == 1:
            ws_handler.update_global_status()
            await asyncio.sleep(0)

    monkeypatch.setattr(ws_handler.IOLoop, "current", lambda: loop)
    monkeypatch.setattr(ws_handler, "write_dgl_status_file", write)
    monkeypatch.setattr(ws_handler, "_status_scheduled", False)
    monkeypatch.setattr(ws_handler, "_status_dirty", False)
    ws_handler.update_global_status()
    ws_handler.update_global_status()
    loop.add_callback.assert_called_once_with(ws_handler._flush_status_updates)
    asyncio.run(ws_handler._flush_status_updates())
    assert len(writes) == 2
    assert not ws_handler._status_scheduled


def test_only_new_spectators_receive_targeted_map():
    game = object.__new__(process_handler.CrawlProcessHandler)
    player, old, new = (make_socket() for _ in range(3))
    for index, socket in enumerate((player, old, new)):
        socket.id = index
    game._receivers = {player, old, new}
    game._fresh_watchers = {new}
    game.handle_process_message('{"msg":"map","clear":true,"spect_only":true}', False)
    game.handle_process_message('{"msg":"player","hp":42}', False)
    game.flush_messages_to_all()

    assert received(old) == received(player) == [{"msg": "player", "hp": 42}]
    assert [m["msg"] for m in received(new)] == ["map", "player"]
    assert not game._fresh_watchers
