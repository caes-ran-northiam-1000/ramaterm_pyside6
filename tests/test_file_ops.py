from pathlib import Path

import pytest

from rot.core.file_ops import atomic_write, classify, human_size, read_text


def test_human_size():
    assert human_size(42) == "42 B"
    assert human_size(1024) == "1.0 KB"
    assert human_size(1024 * 1024) == "1.0 MB"


def test_classify_text_image_and_binary(tmp_path: Path):
    text = tmp_path / "hello.py"
    text.write_text("print('hello')", encoding="utf-8")
    image = tmp_path / "picture.png"
    image.write_bytes(b"not really an image")
    binary = tmp_path / "data.bin"
    binary.write_bytes(b"abc\0def")

    assert classify(text) == "text"
    assert classify(image) == "image"
    assert classify(binary) == "unsupported"


def test_read_text_preserves_crlf_and_detects_legacy_encoding(tmp_path: Path):
    path = tmp_path / "legacy.txt"
    path.write_bytes(b"caf\xe9\r\nnext\r\n")

    content, encoding, crlf = read_text(path)

    assert content == "café\nnext\n"
    assert encoding == "Latin-1"
    assert crlf is True


def test_atomic_write_round_trip_and_preserve_mode(tmp_path: Path):
    path = tmp_path / "file.txt"
    path.write_text("old", encoding="utf-8")
    path.chmod(0o640)

    atomic_write(path, "line one\nline two", "UTF-8", True)

    assert path.read_bytes() == b"line one\r\nline two"
    assert path.stat().st_mode & 0o777 == 0o640


def test_atomic_write_cleans_up_after_encoding_error(tmp_path: Path):
    path = tmp_path / "latin.txt"
    path.write_bytes(b"plain")

    with pytest.raises(UnicodeEncodeError):
        atomic_write(path, "snowman: \u2603", "Latin-1")

    assert path.read_bytes() == b"plain"
    assert sorted(p.name for p in tmp_path.iterdir()) == ["latin.txt"]


def test_file_identity_changes_after_external_edit(tmp_path: Path):
    from rot.core.file_ops import file_identity

    path = tmp_path / "watched.txt"
    path.write_text("first", encoding="utf-8")
    before = file_identity(path)
    path.write_text("a different and longer value", encoding="utf-8")
    after = file_identity(path)
    assert before is not None
    assert after is not None
    assert before != after
