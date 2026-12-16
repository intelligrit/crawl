"""Exercise a local WebTiles lobby with live, simultaneous WebSocket clients."""
import argparse
import asyncio
import json
import math
import time
import zlib

from tornado.websocket import websocket_connect


class Client:
    def __init__(self, socket, compressed):
        self.socket = socket
        self.inflater = zlib.decompressobj(-zlib.MAX_WBITS) if compressed else None

    async def receive(self, expected):
        while True:
            frame = await self.socket.read_message()
            if frame is None:
                raise RuntimeError(f"Socket closed while waiting for {expected}")
            if self.inflater:
                frame = self.inflater.decompress(frame + b"\x00\x00\xff\xff")
            messages = json.loads(frame)["msgs"]
            for message in messages:
                if message["msg"] == "ping":
                    await self.socket.write_message({"msg": "pong"})
            if any(message["msg"] == expected for message in messages):
                return

    async def round_trip(self):
        start = time.monotonic()
        await self.socket.write_message({"msg": "go_lobby"})
        await self.receive("go_lobby")
        return 1000 * (time.monotonic() - start)


async def run(args):
    clients = []

    async def connect(index):
        compressed = index % 10 != 0
        address = args.address[index % len(args.address)]
        socket = await websocket_connect(
            f"ws://{address}/socket",
            subprotocols=[] if compressed else ["no-compression"],
        )
        client = Client(socket, compressed)
        clients.append(client)
        await client.receive("lobby_complete")

    async def batch(calls):
        return await asyncio.wait_for(asyncio.gather(*calls), timeout=60)

    try:
        start = time.monotonic()
        for offset in range(0, args.connections, args.batch_size):
            end = min(offset + args.batch_size, args.connections)
            await batch(connect(i) for i in range(offset, end))
        print(f"{len(clients)} clients in lobby after {time.monotonic() - start:.2f}s",
              flush=True)

        for index in range(args.rounds):
            latencies = []
            start = time.monotonic()
            for offset in range(0, len(clients), args.batch_size):
                group = clients[offset:offset + args.batch_size]
                latencies.extend(await batch(c.round_trip() for c in group))
            latencies.sort()
            p95 = latencies[math.ceil(len(latencies) * 0.95) - 1]
            print(f"Round {index + 1}: {len(latencies)} replies in "
                  f"{time.monotonic() - start:.2f}s, p95 {p95:.1f}ms", flush=True)
    finally:
        for client in clients:
            client.socket.close()


def positive_int(value):
    number = int(value)
    if number < 1:
        raise argparse.ArgumentTypeError("must be positive")
    return number


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8080, help="IPv4 loopback port")
    parser.add_argument("--ipv6-port", type=int, help="also use this IPv6 loopback port")
    parser.add_argument("--connections", type=positive_int, default=1000)
    parser.add_argument("--batch-size", type=positive_int, default=100)
    parser.add_argument("--rounds", type=positive_int, default=3)
    args = parser.parse_args()
    args.address = [f"127.0.0.1:{args.port}"]
    if args.ipv6_port:
        args.address.append(f"[::1]:{args.ipv6_port}")
    asyncio.run(run(args))
