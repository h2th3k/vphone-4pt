#!/usr/bin/env python3
"""Bridge OpenSSH stdio to an iOS guest TCP port through Apple's usbmuxd."""

from __future__ import annotations

import argparse
import asyncio
import os
import socket
import sys
import threading

from pymobiledevice3.usbmux import list_devices, select_device


def error(message: str) -> None:
    print(f"vphone-usbmux-proxy: {message}", file=sys.stderr, flush=True)


async def open_guest_socket(udid: str, port: int) -> socket.socket:
    device = await select_device(udid=udid, connection_type="USB")
    if device is None:
        devices = await list_devices()
        available = ", ".join(d.serial for d in devices) or "none"
        raise RuntimeError(
            f"vphone device {udid} is not available (usbmux devices: {available})"
        )
    return await device.connect(port)


def write_all(fd: int, data: bytes) -> None:
    view = memoryview(data)
    while view:
        written = os.write(fd, view)
        view = view[written:]


def relay_stdin(sock: socket.socket) -> None:
    try:
        while True:
            data = os.read(sys.stdin.fileno(), 65536)
            if not data:
                break
            sock.sendall(data)
    except (BrokenPipeError, ConnectionError, OSError):
        pass
    finally:
        try:
            sock.shutdown(socket.SHUT_WR)
        except OSError:
            pass


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Open a transparent stdio connection to a vphone guest via usbmuxd."
    )
    parser.add_argument("--udid", required=True, help="Exact usbmux device UDID")
    parser.add_argument("--port", required=True, type=int, help="Guest TCP port")
    args = parser.parse_args()

    if not 1 <= args.port <= 65535:
        parser.error("--port must be between 1 and 65535")

    try:
        sock = asyncio.run(open_guest_socket(args.udid, args.port))
        sock.setblocking(True)
    except Exception as exc:
        error(str(exc))
        return 1

    sender = threading.Thread(target=relay_stdin, args=(sock,), daemon=True)
    sender.start()

    try:
        while True:
            data = sock.recv(65536)
            if not data:
                break
            write_all(sys.stdout.fileno(), data)
    except (BrokenPipeError, ConnectionError, OSError) as exc:
        error(str(exc))
        return 1
    finally:
        try:
            sock.close()
        except OSError:
            pass

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
