"""The demo screen: play a case, then be the customer. Uses the demo's own data, so it runs only when asked."""
import os

import pytest
from streamlit.testing.v1 import AppTest


@pytest.mark.skipif(not os.getenv("TEST_DEMO"), reason="set TEST_DEMO=1 to run: it resets the demo data")
def test_demo_screen():
    app = AppTest.from_file("../demo.py", default_timeout=60).run()
    assert not app.exception
    next(b for b in app.button if b.label.startswith("Play the full day")).click().run()
    assert not app.exception and app.metric[0].value == "confirmed"
    next(b for b in app.button if b.label == "Load the mock data again").click().run()
    next(b for b in app.button if b.label == "Call this customer").click().run()
    next(b for b in app.button if b.label == "Press 1").click().run()
    app.chat_input[0].set_value("There is a burning smell").run()
    assert not app.exception and app.metric[0].value == "urgent"
