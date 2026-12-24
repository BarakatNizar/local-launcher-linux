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


def test_inspect_gguf_skips_large_tokenizer_string_array(tmp_path: Path) -> None:
    # GGUF tokenizers routinely contain more than 100,000 vocabulary entries.
    count = 150_001
    header = bytearray(b"GGUF")
    header += struct.pack("<IQQ", 3, 1, 3)
    header += _string("tokenizer.ggml.tokens")
    header += struct.pack("<I", 9)  # ARRAY metadata value
    header += struct.pack("<IQ", 8, count)  # STRING elements + item count
    header += struct.pack("<Q", 0) * count  # valid empty test strings
    header += _string("general.architecture") + struct.pack("<I", 8) + _string("qwen3")
    header += _string("qwen3.context_length") + struct.pack("<I", 4) + struct.pack("<I", 32768)

    path = tmp_path / "large-tokenizer.gguf"
    path.write_bytes(header)

    result = inspect_gguf(path)
    assert result["architecture"] == "qwen3"
    assert result["context_length"] == 32768


def test_inspect_gguf_skips_large_numeric_array(tmp_path: Path) -> None:
    count = 150_001
    header = bytearray(b"GGUF")
    header += struct.pack("<IQQ", 3, 1, 2)
    header += _string("tokenizer.ggml.scores")
    header += struct.pack("<I", 9)
    header += struct.pack("<IQ", 6, count)  # FLOAT32 elements + item count
    header += b"\x00" * (4 * count)
    header += _string("general.architecture") + struct.pack("<I", 8) + _string("llama")

    path = tmp_path / "large-numeric-array.gguf"
    path.write_bytes(header)

    result = inspect_gguf(path)
    assert result["architecture"] == "llama"


def test_inspect_gguf_skips_nested_arrays(tmp_path: Path) -> None:
    header = bytearray(b"GGUF")
    header += struct.pack("<IQQ", 3, 1, 2)
    header += _string("test.nested")
    header += struct.pack("<I", 9)
    header += struct.pack("<IQ", 9, 1)  # one nested ARRAY
    header += struct.pack("<IQ", 8, 1)  # one STRING in the nested array
    header += _string("nested value")
    header += _string("general.architecture") + struct.pack("<I", 8) + _string("llama")

    path = tmp_path / "nested-array.gguf"
    path.write_bytes(header)

    result = inspect_gguf(path)
    assert result["architecture"] == "llama"


def test_inspect_gguf_rejects_array_count_outside_file_bounds(tmp_path: Path) -> None:
    header = bytearray(b"GGUF")
    header += struct.pack("<IQQ", 3, 1, 1)
    header += _string("tokenizer.ggml.tokens")
    header += struct.pack("<I", 9)
    header += struct.pack("<IQ", 8, 150_001)
    header += struct.pack("<Q", 0)  # one item, despite the larger declared count

    path = tmp_path / "truncated-array.gguf"
    path.write_bytes(header)

    try:
        inspect_gguf(path)
    except ValueError as exc:
        assert "tokenizer.ggml.tokens" in str(exc)
        assert "available file data" in str(exc)
    else:
        raise AssertionError("A truncated array must be rejected")


def test_discover_complete_gguf_shard_set(tmp_path: Path) -> None:
    from local_launcher.gguf import discover_shard_set
    files = [tmp_path / f"model-{i:05d}-of-00003.gguf" for i in range(1, 4)]
    for file in files:
        file.write_bytes(b"GGUF")
    assert discover_shard_set(files[1]) == files


def test_discover_gguf_shard_set_rejects_missing_part(tmp_path: Path) -> None:
    from local_launcher.gguf import discover_shard_set
    first = tmp_path / "model-00001-of-00002.gguf"
    first.write_bytes(b"GGUF")
    try:
        discover_shard_set(first)
    except ValueError as exc:
        assert "Incomplete GGUF shard set" in str(exc)
    else:
        raise AssertionError("An incomplete shard set must be rejected")


def test_discover_single_gguf(tmp_path: Path) -> None:
    from local_launcher.gguf import discover_shard_set
    model = tmp_path / "single.gguf"
    model.write_bytes(b"GGUF")
    assert discover_shard_set(model) == [model.resolve()]


def test_discover_gguf_shard_set_rejects_index_outside_total(tmp_path: Path) -> None:
    from local_launcher.gguf import discover_shard_set

    selected = tmp_path / "model-00003-of-00002.gguf"
    selected.write_bytes(b"GGUF")
    (tmp_path / "model-00001-of-00002.gguf").write_bytes(b"GGUF")
    (tmp_path / "model-00002-of-00002.gguf").write_bytes(b"GGUF")
    try:
        discover_shard_set(selected)
    except ValueError as exc:
        assert "index is outside" in str(exc)
    else:
        raise AssertionError("A shard index greater than the declared total must be rejected")
