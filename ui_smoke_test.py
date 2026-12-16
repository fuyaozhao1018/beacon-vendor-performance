"""Check that both default app tabs render with the included case data."""
from pathlib import Path
from streamlit.testing.v1 import AppTest

app = Path(__file__).resolve().parent / "app.py"
at = AppTest.from_file(str(app), default_timeout=30).run()
assert not at.exception, [x.message for x in at.exception]
metrics = {x.label: x.value for x in at.metric}
if (app.parent / "data" / "open_pos.csv").exists() and (app.parent / "data" / "beacon_erp.db").exists():
    assert metrics["PO lines reviewed"] == "44"
    assert metrics["High priority"] == "6"
    assert any("Continental Quality Heat Treat" in block.value for block in at.markdown)
    assert metrics["On-time qty"] == "56.6%"
print("UI smoke test passed")
