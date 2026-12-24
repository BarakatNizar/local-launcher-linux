from __future__ import annotations
import re
import struct
from pathlib import Path
from typing import BinaryIO

_TYPES = {
    0: ("B", 1), 1: ("b", 1), 2: ("H", 2), 3: ("h", 2),
    4: ("I", 4), 5: ("i", 4), 6: ("f", 4), 7: ("?", 1),
    10: ("Q", 8), 11: ("q", 8), 12: ("d", 8),
}

def _read(stream: BinaryIO, size: int) -> bytes:
    data = stream.read(size)
    if len(data) != size:
        raise ValueError("Unexpected end of GGUF header.")
    return data

def _u32(stream: BinaryIO) -> int:
    return struct.unpack("<I", _read(stream, 4))[0]

def _u64(stream: BinaryIO) -> int:
    return struct.unpack("<Q", _read(stream, 8))[0]

def _string(stream: BinaryIO, maximum: int = 1_000_000) -> str:
    length = _u64(stream)
    if length > maximum:
        raise ValueError("GGUF string exceeds safety limit.")
    return _read(stream, length).decode("utf-8", errors="replace")

def _value(stream: BinaryIO, kind: int, depth: int = 0):
    if depth > 4:
        raise ValueError("GGUF array nesting is too deep.")
    if kind == 8:
        return _string(stream)
    if kind == 9:
        element_type, count = _u32(stream), _u64(stream)
        if count > 100_000:
            raise ValueError("GGUF metadata array exceeds safety limit.")
        return [_value(stream, element_type, depth + 1) for _ in range(count)]
    if kind not in _TYPES:
        raise ValueError(f"Unknown GGUF metadata type: {kind}")
    fmt, size = _TYPES[kind]
    return struct.unpack("<" + fmt, _read(stream, size))[0]

def discover_shard_set(path: Path) -> list[Path]:
    """Resolve all files in a standard GGUF -00001-of-000NN shard set."""
    selected = path.expanduser().resolve(strict=True)
    if not selected.is_file() or selected.suffix.lower() != ".gguf":
        raise ValueError("Select a readable GGUF file.")
    match = re.match(r"^(?P<prefix>.+)-(?P<index>\d{5})-of-(?P<total>\d{5})$", selected.stem)
    if not match:
        return [selected]
    selected_index = int(match.group("index"))
    total = int(match.group("total"))
    if total < 2 or total > 10000:
        raise ValueError("GGUF shard count is outside the supported safety limit.")
    if selected_index < 1 or selected_index > total:
        raise ValueError("Selected GGUF shard index is outside the declared shard range.")
    prefix = match.group("prefix")
    expected = [
        selected.with_name(f"{prefix}-{index:05d}-of-{total:05d}.gguf")
        for index in range(1, total + 1)
    ]
    missing = [item.name for item in expected if not item.is_file()]
    if missing:
        preview = ", ".join(missing[:8])
        suffix = " ..." if len(missing) > 8 else ""
        raise ValueError(f"Incomplete GGUF shard set; missing {len(missing)} file(s): {preview}{suffix}")
    return expected


def inspect_gguf(path: Path) -> dict:
    with path.open("rb") as stream:
        if _read(stream, 4) != b"GGUF":
            raise ValueError("Selected file is not GGUF.")
        version = _u32(stream)
        if version not in (2, 3):
            raise ValueError(f"Unsupported GGUF version: {version}")
        tensors, count = _u64(stream), _u64(stream)
        if count > 100_000:
            raise ValueError("GGUF metadata count exceeds safety limit.")
        metadata = {}
        for _ in range(count):
            key, kind = _string(stream, 4096), _u32(stream)
            metadata[key] = _value(stream, kind)
    architecture = metadata.get("general.architecture", "")
    context = metadata.get(f"{architecture}.context_length") if architecture else None
    return {
        "gguf_version": version, "tensor_count": tensors, "metadata_count": count,
        "name": metadata.get("general.name", ""), "architecture": architecture,
        "context_length": context if isinstance(context, int) else None,
        "file_type": metadata.get("general.file_type"),
    }
