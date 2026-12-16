"""End-to-end API checks for the included case and upload workflows.

Install httpx alongside requirements-web.txt before running this script.
"""
from pathlib import Path

from fastapi.testclient import TestClient

from api import app


ROOT = Path(__file__).resolve().parent
client = TestClient(app)


def test_sample_case():
    health = client.get("/api/health")
    assert health.status_code == 200 and health.json()["sample_data"]
    queue = client.get("/api/sample/queue")
    assert queue.status_code == 200, queue.text
    assert len(queue.json()["rows"]) == 44
    assert len(queue.json()["documents"]) == 35
    assert sum(row["Priority"] == "HIGH" for row in queue.json()["rows"]) == 6
    performance = client.get("/api/sample/performance")
    assert performance.status_code == 200, performance.text
    assert performance.json()["focus_vendor_id"] == "V004"
    assert len(performance.json()["monthly"]) >= 6
    for route in ("queue.xlsx", "performance.xlsx", "performance.pptx", "pdf/continental_01.pdf"):
        response = client.get(f"/api/sample/{route}")
        assert response.status_code == 200 and len(response.content) > 100, route


def test_uploaded_case():
    with (ROOT / "data" / "open_pos.csv").open("rb") as csv_file:
        pdf_files = [("pdf_files", (path.name, path.read_bytes(), "application/pdf"))
                     for path in sorted((ROOT / "data" / "confirmations").glob("*.pdf"))]
        response = client.post("/api/queue", files=[("csv_file", ("open_pos.csv", csv_file, "text/csv")), *pdf_files])
    assert response.status_code == 200, response.text
    assert len(response.json()["report"]["rows"]) == 44
    assert response.json()["workbook_base64"]
    with (ROOT / "data" / "beacon_erp.db").open("rb") as db_file:
        response = client.post("/api/performance", files={"db_file": ("beacon_erp.db", db_file, "application/octet-stream")})
    assert response.status_code == 200, response.text
    assert response.json()["report"]["focus_vendor_id"] == "V004"
    assert response.json()["workbook_base64"] and response.json()["deck_base64"]
    invalid = client.post("/api/performance", files={"db_file": ("bad.db", b"not a database", "application/octet-stream")})
    assert invalid.status_code == 422


if __name__ == "__main__":
    test_sample_case()
    test_uploaded_case()
    print("React API smoke test passed")
