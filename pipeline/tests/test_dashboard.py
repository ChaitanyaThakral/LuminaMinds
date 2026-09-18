"""Run every dashboard page on the committed Parquet files and check that none crash."""

import pytest
from streamlit.testing.v1 import AppTest

from pipeline.load.load_raw import ROOT


def test_app_opens_with_simulated_banner():
    app = AppTest.from_file(str(ROOT / "dashboard" / "analytics_app.py"), default_timeout=30).run()
    assert not app.exception
    assert "Data is simulated" in app.warning[0].value


@pytest.mark.parametrize("page", ["engagement_page", "retention_page", "experiment_page"])
def test_page_renders(page):
    app = AppTest.from_string(
        f"from dashboard.analytics_app import {page}\n{page}()", default_timeout=30).run()
    assert not app.exception
    assert app.title


def test_segment_filter_changes_the_numbers():
    app = AppTest.from_string(
        "from dashboard.analytics_app import engagement_page\nengagement_page()", default_timeout=30).run()
    everyone = app.metric[0].value
    app.selectbox[0].select("student").run()
    assert not app.exception
    assert app.metric[0].value != everyone
