"""Minecraft Server List Ping (SLP) & Multiplayer Latency Checker."""
import json
import socket
import struct
import time

def _pack_varint(val: int) -> bytes:
    out = bytearray()
    while True:
        byte = val & 0x7F
        val >>= 7
        out.append(byte | (0x80 if val > 0 else 0))
        if val == 0:
            break
    return bytes(out)

def _read_varint(sock: socket.socket) -> int:
    num = 0
    for i in range(5):
        b = sock.recv(1)
        if not b:
            raise ConnectionError("Closed")
        val = b[0]
        num |= (val & 0x7F) << (7 * i)
        if not (val & 0x80):
            break
    return num

def ping_mc_server(address: str, timeout: float = 3.0) -> dict:
    host, _, port_str = address.strip().partition(":")
    port = int(port_str) if port_str.isdigit() else 25565
    start = time.perf_counter()
    with socket.create_connection((host, port), timeout=timeout) as sock:
        sock.settimeout(timeout)
        hb = host.encode("utf-8")
        hs = _pack_varint(0x00) + _pack_varint(767) + _pack_varint(len(hb)) + hb + struct.pack(">H", port) + _pack_varint(1)
        sock.sendall(_pack_varint(len(hs)) + hs)
        sock.sendall(_pack_varint(1) + _pack_varint(0x00))
        _read_varint(sock)
        _read_varint(sock)
        slen = _read_varint(sock)
        raw = bytearray()
        while len(raw) < slen:
            chunk = sock.recv(slen - len(raw))
            if not chunk:
                break
            raw.extend(chunk)
        ms = round((time.perf_counter() - start) * 1000, 1)
        info = json.loads(raw.decode("utf-8", errors="replace"))
        pl = info.get("players", {})
        return {"latency_ms": ms, "players": f"{pl.get('online', 0)}/{pl.get('max', 0)}"}
