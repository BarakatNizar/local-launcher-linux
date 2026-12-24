import struct
from pathlib import Path

from local_launcher.gguf import inspect_gguf


def _string(value: str) -> bytes:
    encoded = value.encode("utf-8")
    return struct.pack("<Q", len(encoded)) + encoded


def test_inspect_gguf_header(tmp_path: Path) -> None:
    header = bytearray(b"GGUF")
    header += struct.pack("<IQQ", 3, 17, 3)
    header += _string("general.architecture") + struct.pack("<I", 8) + _string("llama")
    header += _string("llama.context_length") + struct.pack("<I", 4) + struct.pack("<I", 4096)
    header += _string("general.name") + struct.pack("<I", 8) + _string("Fixture Model")
    path = tmp_path / "fixture.gguf"
    path.write_bytes(header)

    result = inspect_gguf(path)
    assert result["gguf_version"] == 3
    assert result["tensor_count"] == 17
    assert result["architecture"] == "llama"
    assert result["context_length"] == 4096
    assert result["name"] == "Fixture Model"


def test_reject_non_gguf_file(tmp_path: Path) -> None:
    path = tmp_path / "not-model.bin"
    path.write_bytes(b"NOPE")
    try:
        inspect_gguf(path)
    except ValueError as exc:
        assert "not GGUF" in str(exc)
    else:
        raise AssertionError("Expected invalid GGUF to be rejected")
