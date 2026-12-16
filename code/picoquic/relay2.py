"""Plain forwarding relay: 127.0.0.1:4443 -> 127.0.0.1:4444."""
import asyncio

LISTEN = ("127.0.0.1", 4443)
UP = ("127.0.0.1", 4444)


async def main():
    loop = asyncio.get_running_loop()
    box = {}

    class D(asyncio.DatagramProtocol):
        def connection_made(self, t):
            self.t = t
            box["d"] = t

        def datagram_received(self, data, addr):
            box["c"] = addr
            box["u"].sendto(data, UP)

    box["d"], _ = await loop.create_datagram_endpoint(D, local_addr=LISTEN)

    class U(asyncio.DatagramProtocol):
        def datagram_received(self, data, addr):
            box["d"].sendto(data, box["c"])

    box["u"], _ = await loop.create_datagram_endpoint(U, local_addr=("127.0.0.1", 0))
    print("relay2 up", LISTEN, "->", UP, flush=True)
    while True:
        await asyncio.sleep(1)


asyncio.run(main())