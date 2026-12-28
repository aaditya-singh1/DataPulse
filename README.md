# DataPulse

DataPulse is a local-first Flask SaaS dashboard for dataset upload, data quality analysis, cleaning, anomaly detection, and report generation.

## Features

- CSV, XLS, and XLSX upload with size and extension validation
- Dataset explorer with search and pagination
- Missing, duplicate, empty, constant, outlier, and mixed-quality analysis
- Explainable data quality score
- Configurable cleaning engine with before-and-after results
- Isolation Forest anomaly detection
- PDF, CSV, and XLSX exports
- SQLite-backed dataset, cleaning, and anomaly history
- Responsive navigation and light/dark themes

## Setup

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python app.py
```

Open `http://127.0.0.1:5000`.

Copy `.env.example` to `.env` and set `SECRET_KEY` before deployment.

## Deploy to Render

The included `render.yaml` configures a free Render web service. Free services spin down after 15 minutes without traffic and use an ephemeral filesystem. SQLite data and uploaded, cleaned, or report files are lost when the service spins down, restarts, or redeploys. The next request can take about a minute while the service wakes up.

1. In Render, create a Blueprint from this GitHub repository.
2. Keep the service public only for non-sensitive demo data: this app does not currently require users to sign in, so visitors share the same datasets.

A generated `SECRET_KEY` is configured by the Blueprint. See [Render's free service limitations](https://render.com/docs/free).

## Quality Score

The score starts from completeness (missing-cell percentage) and applies penalties for duplicate rows, empty strings, and constant columns:

- Completeness: up to 100 points
- Duplicate penalty: duplicate-row ratio x 20
- Empty-string penalty: empty-string ratio x 10
- Constant-column penalty: constant-column ratio x 10

The final score is bounded between 0 and 100. It is diagnostic, not a claim that the data is suitable for every use case.

## Example Workflow

1. Upload a CSV or Excel dataset.
2. Explore its records and column types.
3. Review the quality report.
4. Preview and apply cleaning operations.
5. Download the cleaned CSV or generate a PDF report.
6. Select numeric columns and run Isolation Forest for anomalies.# DataPulse

DataPulse is a local-first Flask SaaS dashboard for dataset upload, data quality analysis, cleaning, anomaly detection, and report generation.

## Features

- CSV, XLS, and XLSX upload with size and extension validation
- Dataset explorer with search and pagination
- Missing, duplicate, empty, constant, outlier, and mixed-quality analysis
- Explainable data quality score
- Configurable cleaning engine with before-and-after results
- Isolation Forest anomaly detection
- PDF, CSV, and XLSX exports
- SQLite-backed dataset, cleaning, and anomaly history
- Responsive navigation and light/dark themes

## Setup

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python app.py
```

Open `http://127.0.0.1:5000`.

Copy `.env.example` to `.env` and set `SECRET_KEY` before deployment.

## Deploy to Render

The included `render.yaml` configures a paid Render web service with a 1 GB persistent disk. The app stores its SQLite database, uploads, cleaned files, and reports under `/var/data`, so they survive restarts and deploys.

1. In Render, create a Blueprint from this GitHub repository.
2. Review the service and disk costs shown by Render before confirming.
3. Keep the service public only for non-sensitive demo data: this app does not currently require users to sign in, so visitors share the same datasets.

Render's web-service and disk charges apply; see [Render pricing](https://render.com/pricing). A generated `SECRET_KEY` is configured by the Blueprint.

## Quality Score

The score starts from completeness (missing-cell percentage) and applies penalties for duplicate rows, empty strings, and constant columns:

- Completeness: up to 100 points
- Duplicate penalty: duplicate-row ratio x 20
- Empty-string penalty: empty-string ratio x 10
- Constant-column penalty: constant-column ratio x 10

The final score is bounded between 0 and 100. It is diagnostic, not a claim that the data is suitable for every use case.

## Example Workflow

1. Upload a CSV or Excel dataset.
2. Explore its records and column types.
3. Review the quality report.
4. Preview and apply cleaning operations.
5. Download the cleaned CSV or generate a PDF report.
6. Select numeric columns and run Isolation Forest for anomalies.
