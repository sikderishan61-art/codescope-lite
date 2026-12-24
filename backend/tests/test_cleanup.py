"""Failed uploads and finished analyses must not leave workspaces or temporary files behind."""

from __future__ import annotations

import io
import tarfile
import tempfile
from pathlib import Path

import pytest

from tests.test_analysis_api import API, SAMPLES, _zip_bytes, analyze

UPLOAD = f"{API}/repositories/upload"


def _workspaces(settings) -> list[str]:
    base = Path(settings.workspace_dir)
    return sorted(p.name for p in base.iterdir()) if base.exists() else []


@pytest.fixture
def private_tmp(tmp_path, monkeypatch):
    """Route tempfile to a directory we can inspect afterwards."""
    tmp = tmp_path / "tmp"
    tmp.mkdir()
    monkeypatch.setattr(tempfile, "tempdir", str(tmp))
    return tmp


@pytest.mark.parametrize(
    "payload",
    [
        _zip_bytes({"../evil.py": "x"}),
        _zip_bytes({"ok.py": "x = 1\n", "/abs/evil.py": "x"}),
        _zip_bytes({}),  # no entries at all
        b"not an archive",
    ],
    ids=["zip-slip", "absolute-path", "empty-zip", "garbage"],
)
def test_rejected_uploads_leave_no_workspace_or_temp_files(client, settings, private_tmp, payload) -> None:
    assert client.post(UPLOAD, params={"name": "x.zip"}, content=payload).status_code == 422
    assert _workspaces(settings) == []
    assert list(private_tmp.iterdir()) == []


def test_archive_with_only_directories_is_rejected(client, settings, private_tmp) -> None:
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w") as tf:
        info = tarfile.TarInfo("only-a-folder")
        info.type = tarfile.DIRTYPE
        tf.addfile(info)
    response = client.post(UPLOAD, params={"name": "x.tar"}, content=buffer.getvalue())
    assert response.status_code == 422 and "no files" in response.json()["detail"]
    assert _workspaces(settings) == []


def test_successful_upload_and_analysis_leave_only_the_workspace(client, settings, private_tmp) -> None:
    data = _zip_bytes({"app.py": "import os\n\ndef f():\n    return 1\n", "web/a.js": "var x = 1;\n"})
    repo = client.post(UPLOAD, params={"name": "ok.zip"}, content=data).json()
    assert analyze(client, repo["id"])["status"] == "succeeded"
    assert _workspaces(settings) == [repo["id"]]
    assert list(private_tmp.iterdir()) == []  # upload buffer and tool HOME/config directories are gone


def test_failed_analysis_leaves_no_temp_files(client, private_tmp, tmp_path) -> None:
    folder = tmp_path / "empty_repo"
    folder.mkdir()
    (folder / "notes.txt").write_text("no source here")
    repo = client.post(f"{API}/repositories", json={"url": str(folder)}).json()
    assert analyze(client, repo["id"])["status"] == "failed"
    assert list(private_tmp.iterdir()) == []


def test_analysing_a_local_folder_with_all_tools_leaves_no_temp_files(client, private_tmp, tmp_path) -> None:
    import shutil

    target = tmp_path / "mix"
    shutil.copytree(SAMPLES / "messy_project", target)
    shutil.copytree(SAMPLES / "js_project", target / "web")
    repo = client.post(f"{API}/repositories", json={"url": str(target)}).json()
    assert analyze(client, repo["id"])["status"] == "succeeded"
    assert list(private_tmp.iterdir()) == []
