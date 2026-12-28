import io
import os

import pandas as pd
import pytest

from app import app, db
from services import analyse_dataset, clean_dataset, detect_anomalies, read_dataset


@pytest.fixture()
def client(tmp_path, monkeypatch):
    app.config.update(TESTING=True, WTF_CSRF_ENABLED=False)
    app.config["SQLALCHEMY_DATABASE_URI"] = f"sqlite:///{tmp_path / 'test.db'}"
    with app.app_context():
        db.drop_all()
        db.create_all()
    with app.test_client() as test_client:
        yield test_client


def test_homepage(client):
    response = client.get("/")
    assert response.status_code == 200
    assert b"DataPulse" in response.data
    assert b"No data to summarize" in response.data
    assert b"No anomaly runs yet" in response.data


def test_dashboard_uses_uploaded_dataset_metrics(client):
    source = pd.DataFrame({"first": [10, 10], "second": ["a", "a"]})
    csv_bytes = io.BytesIO()
    source.to_csv(csv_bytes, index=False)
    csv_bytes.seek(0)
    uploaded = client.post(
        "/upload",
        data={"file": (csv_bytes, "dashboard_metrics.csv")},
        content_type="multipart/form-data",
    )
    assert uploaded.status_code == 302
    dataset_id = uploaded.location.rsplit("/", 1)[-1]
    cleaned = client.post(
        f"/clean/{dataset_id}",
        data={"operations": ["remove_duplicates"]},
    )
    assert cleaned.status_code == 200

    dashboard = client.get("/")
    assert dashboard.status_code == 200
    assert b"dashboard_metrics.csv" in dashboard.data
    assert b"Total datasets" in dashboard.data
    assert b"Total rows processed" in dashboard.data
    assert b"Cleaning operations" in dashboard.data
    assert b"qualityTrend" in dashboard.data
    assert b"missingAnalysis" in dashboard.data
    assert b"datasetDistribution" in dashboard.data
    assert b"activityChart" in dashboard.data
    assert b"qualityDistributionChart" in dashboard.data
    search = client.get("/search?q=dashboard_metrics")
    assert search.status_code == 200
    assert search.get_json()["results"][0]["name"] == "dashboard_metrics.csv"
    assert client.get("/search?q=x").get_json()["results"] == []

    for route in (
        f"/explorer/{dataset_id}",
        f"/quality/{dataset_id}",
        f"/clean/{dataset_id}",
        f"/anomaly/{dataset_id}",
        f"/reports",
        f"/settings",
        f"/report/{dataset_id}",
        f"/download/{dataset_id}/csv",
        f"/download/{dataset_id}/xlsx",
    ):
        assert client.get(route).status_code == 200, route


def test_upload_and_invalid_extension(client):
    invalid = client.post("/upload", data={"file": (io.BytesIO(b"bad"), "notes.txt")}, content_type="multipart/form-data")
    assert invalid.status_code == 302

    source = pd.DataFrame({"name": ["Ada", None], "value": [10, 20]})
    csv_bytes = io.BytesIO()
    source.to_csv(csv_bytes, index=False)
    csv_bytes.seek(0)
    response = client.post("/upload", data={"file": (csv_bytes, "people.csv")}, content_type="multipart/form-data")
    assert response.status_code == 302
    assert client.get("/").status_code == 200


def test_quality_duplicate_and_cleaning_preserve_original(tmp_path):
    df = pd.DataFrame({"A": [1, 1, None], "Category": [" X ", " X ", None]})
    analysis = analyse_dataset(df)
    assert analysis["missing_values"] == 2
    assert analysis["duplicate_rows"] == 1

    cleaned, applied = clean_dataset(df, ["remove_duplicates", "fill_numeric", "fill_categorical", "trim_whitespace"])
    assert len(cleaned) == 2
    assert df["A"].isna().sum() == 1
    assert applied


def test_clean_result_page_and_download(client):
    source = pd.DataFrame({
        "name": [" Ada ", None, "Ada"],
        "value": [10, None, 10],
    })
    csv_bytes = io.BytesIO()
    source.to_csv(csv_bytes, index=False)
    csv_bytes.seek(0)
    upload = client.post(
        "/upload",
        data={"file": (csv_bytes, "comparison.csv")},
        content_type="multipart/form-data",
    )
    assert upload.status_code == 302
    dataset_id = upload.location.rsplit("/", 1)[-1]

    result = client.post(
        f"/clean/{dataset_id}",
        data={
            "operations": ["remove_duplicates", "fill_numeric", "fill_categorical", "trim_whitespace"]
        },
    )
    assert result.status_code == 200
    assert b"Before &amp; After Comparison" in result.data
    assert b"Missing Values" in result.data
    assert b"Duplicate Rows" in result.data
    assert b"Download cleaned CSV" in result.data

    marker = b'href="/download-cleaned/'
    start = result.data.index(marker) + len(marker)
    filename = result.data[start:].split(b'"', 1)[0].decode()
    download = client.get(f"/download-cleaned/{filename}")
    assert download.status_code == 200
    assert download.mimetype == "text/csv"


def test_anomaly_detection():
    df = pd.DataFrame({"value": [1, 1, 1, 1, 100]})
    result, error = detect_anomalies(df, ["value"], 0.2)
    assert error is None
    assert "anomaly" in result.columns
    assert int((result["anomaly"] == -1).sum()) >= 1


def test_csv_and_excel_read(tmp_path):
    csv_path = tmp_path / "sample.csv"
    xlsx_path = tmp_path / "sample.xlsx"
    pd.DataFrame({"value": [1, 2]}).to_csv(csv_path, index=False)
    pd.DataFrame({"value": [1, 2]}).to_excel(xlsx_path, index=False)
    assert len(read_dataset(csv_path)) == 2
    assert len(read_dataset(xlsx_path)) == 2
