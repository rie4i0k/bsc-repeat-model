"""Smoke tests: the Streamlit app starts and every tab renders without errors."""
from pathlib import Path

from streamlit.testing.v1 import AppTest

APP = str(Path(__file__).resolve().parent.parent / "app.py")


def _sample_app():
    at = AppTest.from_file(APP, default_timeout=90).run()
    at.sidebar.radio[0].set_value("Bundled sample").run()
    return at


def test_app_runs_with_bundled_sample():
    at = _sample_app()
    assert not at.exception
    assert [t.label for t in at.tabs] == ["Overview", "Cost of each drop-off", "What to fix first",
                                          "How sure are we?", "Before vs after", "Download"]
    assert any("SYNTHETIC SAMPLE DATA" in m.value for m in at.markdown)
    assert any("Start with" in m.value for m in at.markdown)


def test_sliders_and_reset():
    at = _sample_app()
    at.sidebar.slider[0].set_value(0.9).run()
    assert not at.exception
    at.sidebar.button[0].click().run()
    assert not at.exception
    assert at.sidebar.slider[0].value == 0.5


def test_rank_by_annual_saving():
    at = _sample_app()
    at.radio[0].set_value("annual_saving").run()
    assert not at.exception
