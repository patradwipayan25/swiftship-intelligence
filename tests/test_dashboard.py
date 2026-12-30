from pathlib import Path
from streamlit.testing.v1 import AppTest

APP=Path(__file__).resolve().parents[1]/"app.py"

def test_dashboard_initial_and_filtered():
    at=AppTest.from_file(str(APP),default_timeout=30).run()
    assert not at.exception
    assert at.metric[0].value=="$3,720.50"
    assert at.metric[1].value=="24.6%"
    assert at.metric[2].value=="13"
    assert at.metric[3].value=="4"
    at.multiselect[0].set_value(["BlueRoute"]).run()
    assert not at.exception
    assert at.metric[0].value=="$1,215.50"
    at.multiselect[2].set_value([]).run()
    assert not at.exception
    assert at.metric[0].value=="$0.00"

def test_dashboard_detail_selection_and_replay():
    at=AppTest.from_file(str(APP),default_timeout=30).run()
    at.selectbox[0].select_index(1).run()
    assert not at.exception
    assert any("SS-0009" in t.value and "cancelled" in t.value for t in at.text)
    next(b for b in at.button if "Replay" in b.label).click().run()
    assert not at.exception
    assert at.metric[0].value=="$3,720.50"
