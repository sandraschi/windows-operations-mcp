"""Tar extraction must stay inside the target directory (CVE-2007-4559)."""

import io
import tarfile
from pathlib import Path

import pytest

from windows_operations_mcp.tools.archive_tools import _extract_tar
from windows_operations_mcp.tools.portmanteau.archive_management import _extract_blocking


def _tar(path: Path, members: list[tuple[str, bytes]]) -> Path:
    with tarfile.open(path, "w:gz") as tf:
        for name, data in members:
            info = tarfile.TarInfo(name)
            info.size = len(data)
            tf.addfile(info, io.BytesIO(data))
    return path


def test_portmanteau_extract_refuses_traversal(tmp_path):
    archive = _tar(tmp_path / "evil.tar.gz", [("good.txt", b"ok"), ("../escaped.txt", b"pwned")])
    with pytest.raises(tarfile.FilterError):
        _extract_blocking(str(archive), str(tmp_path / "dest"))
    assert not (tmp_path / "escaped.txt").exists()


def test_portmanteau_extract_normal(tmp_path):
    archive = _tar(tmp_path / "ok.tar.gz", [("a.txt", b"a")])
    _extract_blocking(str(archive), str(tmp_path / "dest"))
    assert (tmp_path / "dest" / "a.txt").read_bytes() == b"a"


def test_legacy_extract_tar_refuses_traversal(tmp_path):
    archive = _tar(tmp_path / "evil.tar.gz", [("good.txt", b"ok"), ("../escaped.txt", b"pwned")])
    result = _extract_tar(str(archive), str(tmp_path / "dest"), None)
    assert result["success"] is False
    assert not (tmp_path / "escaped.txt").exists()


def test_legacy_extract_tar_normal(tmp_path):
    archive = _tar(tmp_path / "ok.tar.gz", [("a.txt", b"a")])
    result = _extract_tar(str(archive), str(tmp_path / "dest"), None)
    assert result["success"] is True
    assert (tmp_path / "dest" / "a.txt").read_bytes() == b"a"
