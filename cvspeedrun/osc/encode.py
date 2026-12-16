"""Minimal OSC 1.0 message encoding (float32 / int32 args) — no extra dependency needed."""
import struct


def _pad(b: bytes) -> bytes:
    return b + b"\0" * (4 - len(b) % 4)


def message(address: str, *args) -> bytes:
    if not address.startswith("/"):
        raise ValueError(f"OSC address must start with '/': {address!r}")
    tags, payload = ",", b""
    for a in args:
        if isinstance(a, bool) or isinstance(a, int):
            tags += "i"
            payload += struct.pack(">i", int(a))
        else:
            tags += "f"
            payload += struct.pack(">f", float(a))
    return _pad(address.encode()) + _pad(tags.encode()) + payload


def bundle(messages: list) -> bytes:
    """One OSC bundle (timetag = immediately) so a frame's values arrive together."""
    out = _pad(b"#bundle") + struct.pack(">II", 0, 1)
    for m in messages:
        out += struct.pack(">i", len(m)) + m
    return out
