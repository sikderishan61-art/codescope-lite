from codescope_analyzer import Analyzer, get_info


def test_get_info_reports_name_and_version() -> None:
    info = get_info()
    assert info.name == "codescope-analyzer"
    assert info.version.count(".") == 2


def test_analyzer_protocol_is_runtime_checkable() -> None:
    class Dummy:
        name = "dummy"

        def analyze(self, repository_root):  # type: ignore[no-untyped-def]
            return None

    assert isinstance(Dummy(), Analyzer)
