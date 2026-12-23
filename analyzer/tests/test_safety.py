"""The analyzer must never execute, import or follow anything inside the analysed repository."""

from __future__ import annotations

import io
import os
import tarfile
import zipfile
from pathlib import Path

import pytest
from conftest import needs_eslint, needs_ruff

from codescope_analyzer.archive import ArchiveError, ExtractionLimits, extract_archive
from codescope_analyzer.config import AnalysisConfig
from codescope_analyzer.discovery import discover_sources
from codescope_analyzer.engine import NoSourceFilesError, analyze_directory
from codescope_analyzer.vcs import read_git_info


def _hostile_files(marker: Path) -> dict[str, str]:
    boom = f"from pathlib import Path\nPath({str(marker)!r}).write_text('executed')\n"
    return {
        "setup.py": boom,
        "conftest.py": boom,
        "sitecustomize.py": boom,
        "usercustomize.py": boom,
        "__init__.py": boom,
        "module.py": boom + "\ndef f():\n    return 1\n",
        "pyproject.toml": '[tool.ruff]\nextend = "/etc/passwd"\n',
        "ruff.toml": "this is not valid toml [[[",
        "eslint.config.js": f"require('fs').writeFileSync({str(marker)!r}, 'x');\nmodule.exports = [];\n",
        ".eslintrc.js": f"require('fs').writeFileSync({str(marker)!r}, 'x');\nmodule.exports = {{}};\n",
        "app.js": "var a = 1;\n",
        ".git/config": f"[core]\n\tfsmonitor = touch {marker}\n",
        ".git/HEAD": "ref: refs/heads/main\n",
        ".git/refs/heads/main": "a" * 40 + "\n",
    }


@needs_ruff
def test_hostile_repository_is_analysed_without_executing_anything(make_repo, tmp_path) -> None:
    marker = tmp_path / "executed.marker"
    root = make_repo(_hostile_files(marker))
    result = analyze_directory(root, AnalysisConfig())
    assert not marker.exists(), "repository code or configuration was executed"
    assert {m.path for m in result.files} >= {"module.py", "setup.py", "app.js"}
    assert result.commit_sha == "a" * 40 and result.branch == "main"  # read from files, git never run


@needs_eslint
def test_hostile_eslint_config_not_loaded(make_repo, tmp_path) -> None:
    marker = tmp_path / "eslint.marker"
    root = make_repo({"eslint.config.js": f"require('fs').writeFileSync({str(marker)!r}, 'x');\nmodule.exports = [];\n",
                      "a.js": "var a = 1;\n"})
    analyze_directory(root, AnalysisConfig(run_ruff=False))
    assert not marker.exists()


def test_symlinks_are_never_followed(make_repo, tmp_path) -> None:
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "secret.py").write_text("SECRET = 1\n")
    root = make_repo({"real.py": "x = 1\n"})
    os.symlink(outside, root / "linked_dir")
    os.symlink(outside / "secret.py", root / "linked_file.py")
    found = discover_sources(root, AnalysisConfig())
    assert [f.path for f in found.files] == ["real.py"]
    reasons = {s.path: s.reason for s in found.skipped}
    assert "symbolic link" in reasons["linked_dir"] and "symbolic link" in reasons["linked_file.py"]
    result = analyze_directory(root, AnalysisConfig(run_ruff=False, run_eslint=False))
    assert all("secret" not in f.path for f in result.files)


def test_oversized_binary_and_excluded_files_are_recorded_or_skipped(make_repo) -> None:
    root = make_repo({"big.py": "x = 1\n" * 400, "ok.py": "y = 2\n", "node_modules/dep/index.js": "var a;\n",
                      "gen/skip_me.py": "z = 3\n", "bin.py": "a\x00b"})
    found = discover_sources(root, AnalysisConfig(max_file_bytes=1000, exclude_patterns=("gen",)))
    assert [f.path for f in found.files] == ["ok.py"]
    reasons = {s.path: s.reason for s in found.skipped}
    assert "larger than" in reasons["big.py"] and reasons["bin.py"] == "binary content"


def test_file_limit_is_reported_as_truncation(make_repo) -> None:
    root = make_repo({f"m{i}.py": "x = 1\n" for i in range(5)})
    found = discover_sources(root, AnalysisConfig(max_files=3))
    assert found.truncated and len(found.files) == 3
    result = analyze_directory(root, AnalysisConfig(max_files=3, run_ruff=False, run_eslint=False))
    assert any("Only the first 3 files" in w for w in result.warnings)


def test_empty_repository_is_an_error_not_a_perfect_score(make_repo) -> None:
    with pytest.raises(NoSourceFilesError):
        analyze_directory(make_repo({"README.md": "# hi\n"}), AnalysisConfig(run_ruff=False, run_eslint=False))


def test_git_info_reads_packed_refs_and_rejects_odd_refs(make_repo) -> None:
    sha = "b" * 40
    root = make_repo({".git/HEAD": "ref: refs/heads/dev\n", ".git/packed-refs": f"# pack\n{sha} refs/heads/dev\n"})
    assert (read_git_info(root).commit, read_git_info(root).branch) == (sha, "dev")
    root = make_repo({".git/HEAD": "ref: refs/../../etc/passwd\n"}, name="evil")
    assert read_git_info(root).commit is None


# --- archive extraction ---------------------------------------------------------------------
def _zip(path: Path, entries: dict[str, bytes]) -> Path:
    with zipfile.ZipFile(path, "w") as zf:
        for name, data in entries.items():
            zf.writestr(name, data)
    return path


def test_extract_zip_happy_path_and_no_exec_bits(tmp_path) -> None:
    archive = _zip(tmp_path / "a.zip", {"proj/a.py": b"x = 1\n", "proj/sub/b.py": b"y = 2\n"})
    report = extract_archive(archive, tmp_path / "out")
    assert report.files == 2
    mode = (tmp_path / "out/proj/a.py").stat().st_mode & 0o777
    assert mode & 0o111 == 0


@pytest.mark.parametrize("name", ["../evil.py", "a/../../evil.py", "/abs/evil.py", "C:/evil.py", "..\\evil.py"])
def test_zip_slip_is_rejected_and_nothing_is_left_behind(tmp_path, name) -> None:
    archive = _zip(tmp_path / "a.zip", {name: b"boom"})
    with pytest.raises(ArchiveError):
        extract_archive(archive, tmp_path / "out")
    assert not (tmp_path / "evil.py").exists() and not (tmp_path / "out").exists()


def test_tar_symlinks_are_skipped_not_extracted(tmp_path) -> None:
    archive = tmp_path / "a.tar.gz"
    with tarfile.open(archive, "w:gz") as tf:
        data = b"x = 1\n"
        info = tarfile.TarInfo("p/a.py")
        info.size = len(data)
        tf.addfile(info, io.BytesIO(data))
        link = tarfile.TarInfo("p/link")
        link.type = tarfile.SYMTYPE
        link.linkname = "/etc/passwd"
        tf.addfile(link)
    report = extract_archive(archive, tmp_path / "out")
    assert report.files == 1 and [s.path for s in report.skipped] == ["p/link"]
    assert not (tmp_path / "out/p/link").exists()


def test_tar_traversal_rejected(tmp_path) -> None:
    archive = tmp_path / "a.tar"
    with tarfile.open(archive, "w") as tf:
        info = tarfile.TarInfo("../evil.py")
        info.size = 1
        tf.addfile(info, io.BytesIO(b"x"))
    with pytest.raises(ArchiveError):
        extract_archive(archive, tmp_path / "out")


def test_decompression_bomb_is_stopped_by_streamed_size_limit(tmp_path) -> None:
    archive = _zip(tmp_path / "bomb.zip", {"big.py": b"0" * 5_000_000})
    with pytest.raises(ArchiveError, match="size limit"):
        extract_archive(archive, tmp_path / "out", ExtractionLimits(max_total_bytes=100_000, max_file_bytes=100_000))
    assert not (tmp_path / "out").exists()


def test_entry_count_limit_and_unknown_format(tmp_path) -> None:
    archive = _zip(tmp_path / "many.zip", {f"f{i}.py": b"x" for i in range(10)})
    with pytest.raises(ArchiveError, match="more than"):
        extract_archive(archive, tmp_path / "out", ExtractionLimits(max_entries=5))
    junk = tmp_path / "junk.zip"
    junk.write_bytes(b"not an archive at all")
    with pytest.raises(ArchiveError, match="Unsupported"):
        extract_archive(junk, tmp_path / "out2")


def test_pathological_inputs_do_not_crash_the_engine(make_repo) -> None:
    root = make_repo({
        "deep.py": "x = " + "(" * 3000 + "1" + ")" * 3000 + "\n",
        "py2.py": "print 'hello'\nexec 'x'\n",
        "latin1.py": "# -*- coding: latin-1 -*-\nname = 'caf\xe9'\n",
        "ok.py": "def f():\n    return 1\n",
        "deep.js": "var a = " + "[" * 2000 + "]" * 2000 + ";\n",
    })
    (root / "invalid_utf8.py").write_bytes(b"x = '\xff\xfe'\n")
    result = analyze_directory(root, AnalysisConfig(run_ruff=False, run_eslint=False))
    by_path = {m.path: m for m in result.files}
    assert by_path["ok.py"].parse_error is None
    assert by_path["py2.py"].parse_error and by_path["deep.py"].parse_error
    parse_findings = {f.path for f in result.findings if f.rule == "CS-PARSE001"}
    assert {"py2.py", "deep.py"} <= parse_findings


def test_medium_sized_repository_is_analysed_completely(make_repo) -> None:
    """Regression guard against accidental quadratic behaviour: 150 modules (about 6,000 lines) must be
    analysed fully and finish well inside a generous bound (typical run: about 1 second)."""
    import time

    body = "def func_{i}_{f}(items, limit={f}):\n    total = 0\n    for item in items:\n        if item > limit:\n            total += item * {i}\n        else:\n            total -= 1\n    return total\n\n\n"
    files = {f"pkg{i % 10}/mod{i}.py": "import os\n\n" + "".join(body.format(i=i, f=f) for f in range(8)) for i in range(150)}
    root = make_repo(files)
    started = time.perf_counter()
    result = analyze_directory(root)
    elapsed = time.perf_counter() - started
    assert len([f for f in result.files if f.language == "python"]) == 150
    assert len(result.functions) == 150 * 8
    assert sum(1 for f in result.findings if f.rule == "CS-IMP001") == 150
    assert elapsed < 60, f"medium repository took {elapsed:.1f}s"
