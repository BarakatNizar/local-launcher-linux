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

_MAX_ARRAY_DEPTH = 64
_MAX_METADATA_KEY_LENGTH = 4096
_MAX_RETAINED_STRING_LENGTH = 1_000_000


def _read(stream: BinaryIO, size: int) -> bytes:
    data = stream.read(size)
    if len(data) != size:
        raise ValueError("Unexpected end of GGUF header.")
    return data


def _u32(stream: BinaryIO) -> int:
    return struct.unpack("<I", _read(stream, 4))[0]


def _u64(stream: BinaryIO) -> int:
    return struct.unpack("<Q", _read(stream, 8))[0]


def _remaining_bytes(stream: BinaryIO) -> int:
    """Return bytes remaining in a seekable GGUF file without changing position."""
    position = stream.tell()
    stream.seek(0, 2)
    end = stream.tell()
    stream.seek(position)
    return max(0, end - position)


def _skip_bytes(stream: BinaryIO, size: int) -> None:
    """Skip bytes only after proving the requested range exists in the file."""
    if size < 0 or size > _remaining_bytes(stream):
        raise ValueError("Unexpected end of GGUF header.")
    stream.seek(size, 1)


def _string(stream: BinaryIO, maximum: int = _MAX_RETAINED_STRING_LENGTH) -> str:
    length = _u64(stream)
    if maximum is not None and length > maximum:
        raise ValueError("GGUF string exceeds safety limit.")
    return _read(stream, length).decode("utf-8", errors="replace")


def _skip_array(stream: BinaryIO, depth: int) -> None:
    """Validate and skip an array without materializing its elements in memory."""
    if depth > _MAX_ARRAY_DEPTH:
        raise ValueError("GGUF array nesting is too deep.")

    element_type = _u32(stream)
    count = _u64(stream)

    if element_type == 8:
        # A string always starts with an eight-byte length prefix. Check this
        # lower bound before looping, then validate each variable-sized string.
        if count > _remaining_bytes(stream) // 8:
            raise ValueError("GGUF metadata array length exceeds available file data.")
        for _ in range(count):
            _skip_bytes(stream, _u64(stream))
        return

    if element_type == 9:
        # A nested array starts with a four-byte type and an eight-byte count.
        if count > _remaining_bytes(stream) // 12:
            raise ValueError("GGUF metadata array length exceeds available file data.")
        for _ in range(count):
            _skip_array(stream, depth + 1)
        return

    element = _TYPES.get(element_type)
    if element is None:
        raise ValueError(f"Unknown GGUF metadata array element type: {element_type}")

    _, element_size = element
    total_size = count * element_size
    _skip_bytes(stream, total_size)


def _skip_value(stream: BinaryIO, kind: int, depth: int = 0) -> None:
    """Consume an unneeded metadata value without allocating it."""
    if depth > _MAX_ARRAY_DEPTH:
        raise ValueError("GGUF array nesting is too deep.")

    if kind == 8:
        _skip_bytes(stream, _u64(stream))
        return
    if kind == 9:
        _skip_array(stream, depth)
        return

    element = _TYPES.get(kind)
    if element is None:
        raise ValueError(f"Unknown GGUF metadata type: {kind}")
    _skip_bytes(stream, element[1])


def _value(stream: BinaryIO, kind: int, depth: int = 0):
    """Read a scalar metadata value; validate and skip arrays without loading them.

    Model inspection only needs a handful of scalar fields. Tokenizer arrays can
    contain hundreds of thousands of strings, so retaining them would waste
    memory and impose an arbitrary model-size limit.
    """
    if depth > _MAX_ARRAY_DEPTH:
        raise ValueError("GGUF array nesting is too deep.")
    if kind == 8:
        return _string(stream)
    if kind == 9:
        _skip_array(stream, depth)
        return None
    if kind not in _TYPES:
        raise ValueError(f"Unknown GGUF metadata type: {kind}")

    fmt, _ = _TYPES[kind]
    return struct.unpack("<" + fmt, _read(stream, _TYPES[kind][1]))[0]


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

        # Each KV pair requires at least an empty string length, a type tag,
        # and the smallest possible scalar payload (8 + 4 + 1 bytes).
        if count > _remaining_bytes(stream) // 13:
            raise ValueError("GGUF metadata count exceeds available file data.")

        metadata = {}
        wanted_keys = {"general.architecture", "general.name", "general.file_type"}
        for _ in range(count):
            key = _string(stream, _MAX_METADATA_KEY_LENGTH)
            kind = _u32(stream)
            try:
                if key in wanted_keys or key.endswith(".context_length"):
                    metadata[key] = _value(stream, kind)
                else:
                    _skip_value(stream, kind)
            except ValueError as exc:
                raise ValueError(f"Invalid GGUF metadata field {key!r}: {exc}") from exc

    architecture = metadata.get("general.architecture", "")
    context = metadata.get(f"{architecture}.context_length") if isinstance(architecture, str) else None
    return {
        "gguf_version": version, "tensor_count": tensors, "metadata_count": count,
        "name": metadata.get("general.name", "") or "",
        "architecture": architecture if isinstance(architecture, str) else "",
        "context_length": context if isinstance(context, int) else None,
        "file_type": metadata.get("general.file_type"),
    }
