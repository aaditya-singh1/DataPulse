import os
import secrets
import uuid
from datetime import datetime, timedelta
from io import BytesIO
from pathlib import Path

import pandas as pd
from flask import (
    Flask, abort, flash, jsonify, redirect, render_template, request,
    send_file, session, url_for
)
from flask_sqlalchemy import SQLAlchemy
from flask_wtf.csrf import CSRFProtect
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas
from werkzeug.utils import secure_filename

from services import (
    analyse_dataset, clean_dataset, detect_anomalies,
    preview_dataframe, quality_score, read_dataset
)


BASE_DIR = Path(__file__).resolve().parent DATA_DIR = Path(os.getenv("DATAPULSE_DATA_DIR", str(BASE_DIR))).expanduser()
UPLOAD_FOLDER = DATA_DIR / "uploads"
CLEANED_FOLDER = DATA_DIR / "cleaned"
REPORT_FOLDER = DATA_DIR / "reports"
INSTANCE_FOLDER = DATA_DIR / "instance" for folder in (UPLOAD_FOLDER, CLEANED_FOLDER, REPORT_FOLDER, INSTANCE_FOLDER):
    folder.mkdir(parents=True, exist_ok=True)

app = Flask(__name__)
app.config["SECRET_KEY"] = os.getenv("SECRET_KEY") or secrets.token_hex(32)
app.config["SQLALCHEMY_DATABASE_URI"] = os.getenv(
    "DATABASE_URL", f"sqlite:///{INSTANCE_FOLDER / 'datapulse.db'}"
)
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
app.config["MAX_CONTENT_LENGTH"] = int(os.getenv("MAX_UPLOAD_MB", "25")) * 1024 * 1024
app.config["UPLOAD_FOLDER"] = str(UPLOAD_FOLDER)



db = SQLAlchemy(app)
csrf = CSRFProtect(app)

ALLOWED_EXTENSIONS = {"csv", "xlsx", "xls"}


class Dataset(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    original_name = db.Column(db.String(255), nullable=False)
    stored_name = db.Column(db.String(255), nullable=False, unique=True)
    file_type = db.Column(db.String(10), nullable=False)
    file_size = db.Column(db.Integer, nullable=False)
    row_count = db.Column(db.Integer, nullable=False)
    column_count = db.Column(db.Integer, nullable=False)
    missing_values = db.Column(db.Integer, nullable=False, default=0)
    duplicate_rows = db.Column(db.Integer, nullable=False, default=0)
    quality_score = db.Column(db.Float, nullable=False, default=0)
    uploaded_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)


class CleaningHistory(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    dataset_id = db.Column(db.Integer, db.ForeignKey("dataset.id"), nullable=False)
    operations = db.Column(db.String(500), nullable=False)
    cleaned_name = db.Column(db.String(255), nullable=False)
    before_rows = db.Column(db.Integer, nullable=False)
    after_rows = db.Column(db.Integer, nullable=False)
    before_missing = db.Column(db.Integer, nullable=False)
    after_missing = db.Column(db.Integer, nullable=False)
    before_duplicates = db.Column(db.Integer, nullable=False)
    after_duplicates = db.Column(db.Integer, nullable=False)
    before_quality = db.Column(db.Float, nullable=False)
    after_quality = db.Column(db.Float, nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)


class AnomalyHistory(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    dataset_id = db.Column(db.Integer, db.ForeignKey("dataset.id"), nullable=False)
    columns = db.Column(db.String(500), nullable=False)
    anomaly_count = db.Column(db.Integer, nullable=False)
    total_count = db.Column(db.Integer, nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)


def allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


def get_dataset(dataset_id):
    dataset = db.session.get(Dataset, dataset_id)
    if not dataset:
        abort(404)
    return dataset


def dataset_path(dataset):
    path = UPLOAD_FOLDER / dataset.stored_name
    if not path.is_file():
        abort(404)
    return path


def upload_csv_export(df, name):
    filename = f"anomalies_{name.rsplit('.', 1)[0]}.csv"
    path = CLEANED_FOLDER / filename
    df.to_csv(path, index=False)
    return filename, path


with app.app_context():
    db.create_all()


@app.context_processor
def inject_globals():
    datasets = Dataset.query.order_by(Dataset.uploaded_at.desc()).limit(8).all()
    return {"nav_datasets": datasets}


@app.route("/")
def dashboard():
    datasets = Dataset.query.order_by(Dataset.uploaded_at.desc()).all()
    cleaning = CleaningHistory.query.order_by(CleaningHistory.created_at.desc()).limit(8).all()
    cleaning_history = CleaningHistory.query.with_entities(
        CleaningHistory.operations, CleaningHistory.created_at
    ).all()
    anomaly_runs = AnomalyHistory.query.order_by(AnomalyHistory.created_at.desc()).limit(8).all()
    total_rows = sum(item.row_count for item in datasets)
    total_columns = sum(item.column_count for item in datasets)
    missing_values = sum(item.missing_values for item in datasets)
    duplicate_rows = sum(item.duplicate_rows for item in datasets)
    scores = [item.quality_score for item in datasets]
    quality = round(sum(scores) / len(scores), 2) if scores else 0
    cleaning_operation_count = sum(
        len([
            operation for operation in (item.operations or "").split(",")
            if operation.strip() and operation.strip() != "No operations changed data"
        ])
        for item in cleaning_history
    )

    recent_datasets = datasets[:12]
    trend_by_day = {}
    quality_by_day = {}
    cleaning_by_day = {}
    for item in datasets:
        day = item.uploaded_at.strftime("%Y-%m-%d")
        trend_by_day[day] = trend_by_day.get(day, 0) + 1
        score_total, dataset_count = quality_by_day.get(day, (0.0, 0))
        quality_by_day[day] = (score_total + item.quality_score, dataset_count + 1)

    for operations, created_at in cleaning_history:
        day = created_at.strftime("%Y-%m-%d")
        count = len([
            operation for operation in (operations or "").split(",")
            if operation.strip() and operation.strip() != "No operations changed data"
        ])
        cleaning_by_day[day] = cleaning_by_day.get(day, 0) + count

    file_type_counts = {}
    for item in datasets:
        file_type_counts[item.file_type.upper()] = file_type_counts.get(item.file_type.upper(), 0) + 1

    anomaly_by_dataset = {}
    for run in anomaly_runs:
        dataset = db.session.get(Dataset, run.dataset_id)
        if dataset:
            summary = anomaly_by_dataset.setdefault(
                dataset.id,
                {"label": f"{dataset.original_name[:17]} #{dataset.id}", "count": 0},
            )
            summary["count"] += run.anomaly_count

    activity_days = []
    activity_timestamps = [item.uploaded_at for item in datasets]
    activity_timestamps.extend(created_at for _, created_at in cleaning_history)
    if activity_timestamps:
        latest_activity_day = max(item.date() for item in activity_timestamps)
        activity_days = [
            (latest_activity_day - timedelta(days=13 - offset)).strftime("%Y-%m-%d")
            for offset in range(14)
        ]

    quality_days = []
    if datasets:
        latest_quality_day = max(item.uploaded_at.date() for item in datasets)
        quality_days = [
            (latest_quality_day - timedelta(days=13 - offset)).strftime("%Y-%m-%d")
            for offset in range(14)
        ]

    return render_template(
        "dashboard.html",
        datasets=recent_datasets,
        cleaning=cleaning,
        anomaly_runs=anomaly_runs,
        total_datasets=len(datasets),
        total_rows=total_rows,
        total_columns=total_columns,
        missing_values=missing_values,
        duplicate_rows=duplicate_rows,
        quality_score=quality,
        cleaning_operation_count=cleaning_operation_count,
        quality_distribution={
            "healthy": sum(1 for score in scores if score >= 80),
            "attention": sum(1 for score in scores if 60 <= score < 80),
            "critical": sum(1 for score in scores if score < 60),
        },
        quality_trend={
            "labels": quality_days,
            "values": [
                round(quality_by_day[day][0] / quality_by_day[day][1], 2)
                if day in quality_by_day else None
                for day in quality_days
            ],
        },
        missing_analysis={
            "labels": [item.original_name[:18] for item in reversed(datasets[:8])],
            "values": [item.missing_values for item in reversed(datasets[:8])],
        },
        dataset_distribution={
            "labels": list(file_type_counts.keys()),
            "values": list(file_type_counts.values()),
        },
        activity_trend={
            "labels": activity_days,
            "uploads": [trend_by_day.get(day, 0) for day in activity_days],
            "cleaning_operations": [cleaning_by_day.get(day, 0) for day in activity_days],
        },
        anomaly_summary={
            "labels": [item["label"] for item in list(anomaly_by_dataset.values())[:8]],
            "values": [item["count"] for item in list(anomaly_by_dataset.values())[:8]],
            "run_count": len(anomaly_runs),
        },
    )


@app.route("/search")
def search_datasets():
    query = request.args.get("q", "").strip()[:100]
    if len(query) < 2:
        return jsonify(results=[])

    matches = (
        Dataset.query
        .filter(Dataset.original_name.ilike(f"%{query}%"))
        .order_by(Dataset.uploaded_at.desc())
        .limit(8)
        .all()
    )
    return jsonify(results=[
        {
            "name": item.original_name,
            "details": f"{item.row_count:,} rows · {item.column_count:,} columns",
            "url": url_for("explorer", dataset_id=item.id),
        }
        for item in matches
    ])


@app.route("/upload", methods=["GET", "POST"])
def upload():
    if request.method == "GET":
        return render_template("upload.html")

    file = request.files.get("file")
    if not file or not file.filename:
        flash("Please select a file.", "danger")
        return redirect(url_for("upload"))
    if not allowed_file(file.filename):
        flash("Only CSV, XLS, and XLSX files are supported.", "danger")
        return redirect(url_for("upload"))

    original_name = secure_filename(file.filename)
    if not original_name:
        flash("The filename is invalid.", "danger")
        return redirect(url_for("upload"))

    extension = original_name.rsplit(".", 1)[1].lower()
    stored_name = f"{datetime.utcnow().strftime('%Y%m%d%H%M%S')}_{uuid.uuid4().hex[:10]}.{extension}"
    path = UPLOAD_FOLDER / stored_name
    file.save(path)

    try:
        df = read_dataset(path)
        if df.empty:
            raise ValueError("The uploaded dataset is empty.")
        analysis = analyse_dataset(df)
        dataset = Dataset(
            original_name=original_name,
            stored_name=stored_name,
            file_type=extension.upper(),
            file_size=path.stat().st_size,
            row_count=analysis["total_rows"],
            column_count=analysis["total_columns"],
            missing_values=analysis["missing_values"],
            duplicate_rows=analysis["duplicate_rows"],
            quality_score=analysis["quality_score"],
        )
        db.session.add(dataset)
        db.session.commit()
        session["dataset_id"] = dataset.id
        flash("Dataset uploaded and analysed successfully.", "success")
        return redirect(url_for("explorer", dataset_id=dataset.id))
    except Exception as error:
        if path.exists():
            path.unlink()
        flash(f"Unable to read dataset: {error}", "danger")
        return redirect(url_for("upload"))


@app.route("/explorer/<int:dataset_id>")
def explorer(dataset_id):
    dataset = get_dataset(dataset_id)
    df = read_dataset(dataset_path(dataset))
    page = request.args.get("page", 1)
    per_page = request.args.get("per_page", 25)
    search = request.args.get("search", "").strip()
    records, total, pages, page, per_page = preview_dataframe(df, page, per_page, search)
    analysis = analyse_dataset(df)
    return render_template(
        "explorer.html",
        dataset=dataset,
        columns=df.columns.tolist(),
        dtypes={str(column): str(dtype) for column, dtype in df.dtypes.items()},
        records=records,
        total=total,
        pages=pages,
        page=page,
        per_page=per_page,
        search=search,
        analysis=analysis,
    )


@app.route("/quality/<int:dataset_id>")
def quality(dataset_id):
    dataset = get_dataset(dataset_id)
    df = read_dataset(dataset_path(dataset))
    analysis = analyse_dataset(df)
    return render_template("quality.html", dataset=dataset, analysis=analysis)


@app.route("/clean/<int:dataset_id>", methods=["GET", "POST"])
def cleaning(dataset_id):
    dataset = get_dataset(dataset_id)
    df = read_dataset(dataset_path(dataset))
    before_analysis = analyse_dataset(df)
    options = request.form.getlist("operations") if request.method == "POST" else [
        "remove_duplicates", "fill_numeric", "fill_categorical",
        "trim_whitespace", "remove_empty_rows", "remove_empty_columns"
    ]
    numeric_method = request.form.get("numeric_method", "median")
    categorical_fill = request.form.get("categorical_fill", "__mode__")

    cleaned, applied = clean_dataset(df, options, numeric_method, categorical_fill)
    after_analysis = analyse_dataset(cleaned)

    if request.method == "POST":
        cleaned_name = f"cleaned_{uuid.uuid4().hex[:12]}_{dataset.stored_name.rsplit('.', 1)[0]}.csv"
        cleaned_path = CLEANED_FOLDER / cleaned_name
        cleaned.to_csv(cleaned_path, index=False)
        history = CleaningHistory(
            dataset_id=dataset.id,
            operations=", ".join(applied) or "No operations changed data",
            cleaned_name=cleaned_name,
            before_rows=before_analysis["total_rows"],
            after_rows=after_analysis["total_rows"],
            before_missing=before_analysis["missing_values"],
            after_missing=after_analysis["missing_values"],
            before_duplicates=before_analysis["duplicate_rows"],
            after_duplicates=after_analysis["duplicate_rows"],
            before_quality=before_analysis["quality_score"],
            after_quality=after_analysis["quality_score"],
        )
        db.session.add(history)
        db.session.commit()
        flash("Cleaning completed and saved separately.", "success")
        return render_template(
            "clean_result.html",
            dataset=dataset,
            history=history,
            before=before_analysis,
            after=after_analysis,
            applied=applied,
            cleaned_file_size=cleaned_path.stat().st_size,
        )

    preview_records = cleaned.head(25).where(pd.notna(cleaned.head(25)), None).to_dict(orient="records")
    return render_template(
        "cleaning.html",
        dataset=dataset,
        before=before_analysis,
        after=after_analysis,
        preview_columns=cleaned.columns.tolist(),
        preview_records=preview_records,
        applied=applied,
    )


@app.route("/anomaly/<int:dataset_id>", methods=["GET", "POST"])
def anomalies(dataset_id):
    dataset = get_dataset(dataset_id)
    df = read_dataset(dataset_path(dataset))
    numeric_columns = df.select_dtypes(include="number").columns.tolist()
    selected = request.form.getlist("columns") if request.method == "POST" else numeric_columns
    result, error = detect_anomalies(
        df, selected,
        float(request.form.get("contamination", "0.05")) if request.method == "POST" else 0.05
    )
    anomaly_count = int((result["anomaly"] == -1).sum()) if "anomaly" in result else 0
    if request.method == "POST" and not error:
        history = AnomalyHistory(
            dataset_id=dataset.id,
            columns=", ".join(selected),
            anomaly_count=anomaly_count,
            total_count=len(df),
        )
        db.session.add(history)
        db.session.commit()
        filename, _ = upload_csv_export(result, dataset.original_name)
        session["last_anomaly_file"] = filename
    else:
        filename = None

    anomaly_records = result[result["anomaly"] == -1].head(50).where(
        pd.notna(result[result["anomaly"] == -1].head(50)), None
    ).to_dict(orient="records") if "anomaly" in result else []

    return render_template(
        "anomaly.html",
        dataset=dataset,
        numeric_columns=numeric_columns,
        selected=selected,
        anomaly_count=anomaly_count,
        anomaly_percentage=round((anomaly_count / len(df)) * 100, 2) if len(df) else 0,
        anomaly_records=anomaly_records,
        anomaly_columns=[column for column in result.columns if column not in {"anomaly", "anomaly_score"}],
        error=error,
        filename=filename,
    )


@app.route("/download/<int:dataset_id>/<kind>")
def download(dataset_id, kind):
    dataset = get_dataset(dataset_id)
    df = read_dataset(dataset_path(dataset))
    output = BytesIO()
    if kind == "csv":
        df.to_csv(output, index=False)
        mimetype = "text/csv"
        download_name = f"{dataset.original_name.rsplit('.', 1)[0]}.csv"
    elif kind == "xlsx":
        with pd.ExcelWriter(output, engine="openpyxl") as writer:
            df.to_excel(writer, index=False, sheet_name="Dataset")
        mimetype = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        download_name = f"{dataset.original_name.rsplit('.', 1)[0]}.xlsx"
    else:
        abort(404)
    output.seek(0)
    return send_file(output, as_attachment=True, download_name=download_name, mimetype=mimetype)


@app.route("/download-cleaned/<path:filename>")
def download_cleaned(filename):
    safe_name = secure_filename(filename)
    path = CLEANED_FOLDER / safe_name
    if not path.is_file():
        abort(404)
    return send_file(
        path,
        as_attachment=True,
        download_name=safe_name,
        mimetype="text/csv",
    )


@app.route("/report/<int:dataset_id>")
def report_pdf(dataset_id):
    dataset = get_dataset(dataset_id)
    df = read_dataset(dataset_path(dataset))
    analysis = analyse_dataset(df)
    output = BytesIO()
    pdf = canvas.Canvas(output, pagesize=A4)
    width, height = A4
    y = height - 50
    pdf.setFont("Helvetica-Bold", 18)
    pdf.drawString(50, y, "DataPulse Data Quality Report")
    y -= 35
    pdf.setFont("Helvetica", 10)
    rows = [
        f"Dataset: {dataset.original_name}",
        f"Generated: {datetime.utcnow().strftime('%Y-%m-%d %H:%M UTC')}",
        f"Dimensions: {analysis['total_rows']} rows x {analysis['total_columns']} columns",
        f"Quality score: {analysis['quality_score']}/100",
        f"Missing values: {analysis['missing_values']}",
        f"Duplicate rows: {analysis['duplicate_rows']}",
        f"Empty strings: {analysis['empty_strings']}",
    ]
    for line in rows:
        pdf.drawString(50, y, line)
        y -= 18
    y -= 12
    pdf.setFont("Helvetica-Bold", 12)
    pdf.drawString(50, y, "Column Quality Summary")
    y -= 22
    pdf.setFont("Helvetica", 8)
    for column in analysis["column_results"]:
        line = (
            f"{column['name']} | {column['dtype']} | missing {column['missing']} "
            f"({column['missing_pct']}%) | unique {column['unique']} | "
            f"outliers {column['outliers']} | {column['status']}"
        )
        pdf.drawString(50, y, line[:105])
        y -= 13
        if y < 55:
            pdf.showPage()
            y = height - 50
            pdf.setFont("Helvetica", 8)
    pdf.save()
    output.seek(0)
    return send_file(
        output,
        as_attachment=True,
        download_name=f"datapulse_report_{dataset.id}.pdf",
        mimetype="application/pdf",
    )


@app.route("/reports")
def reports():
    datasets = Dataset.query.order_by(Dataset.uploaded_at.desc()).all()
    cleaning = CleaningHistory.query.order_by(CleaningHistory.created_at.desc()).all()
    anomalies = AnomalyHistory.query.order_by(AnomalyHistory.created_at.desc()).all()
    return render_template("reports.html", datasets=datasets, cleaning=cleaning, anomalies=anomalies)


@app.route("/settings", methods=["GET", "POST"])
def settings():
    if request.method == "POST":
        flash("Theme preference saved.", "success")
        session["theme"] = request.form.get("theme", "light")
    return render_template("settings.html", theme=session.get("theme", "light"))


@app.errorhandler(413)
def file_too_large(error):
    flash("The uploaded file exceeds the configured size limit.", "danger")
    return redirect(url_for("upload"))


@app.errorhandler(404)
def not_found(error):
    return render_template("error.html", code=404, message="The requested page or file was not found."), 404


@app.errorhandler(500)
def server_error(error):
    db.session.rollback()
    return render_template("error.html", code=500, message="An unexpected server error occurred."), 500


if __name__ == "__main__":
    app.run(debug=os.getenv("FLASK_DEBUG", "0") == "1")
