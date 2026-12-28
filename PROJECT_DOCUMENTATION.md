# DataPulse Project Documentation

## Problem Statement

Organizations frequently receive incomplete, duplicated, or inconsistent tabular data. DataPulse provides an accessible local platform for measuring and improving dataset quality before downstream use.

## Architecture

- Flask application and HTTP routes
- SQLAlchemy/SQLite persistence
- Pandas-based dataset services
- Scikit-learn Isolation Forest
- ReportLab PDF generation
- Bootstrap-free responsive HTML/CSS/JavaScript UI

## Main Modules

- `app.py`: application configuration, models, routes, downloads, and reports
- `services.py`: data analysis, cleaning, pagination, and anomaly detection
- `templates/`: server-rendered application pages
- `static/`: design system and Chart.js interactions

## Security

Uploads use secure filenames and UUID-based internal names, extension allowlists, and a maximum upload size. CSRF protection is enabled. Downloads are resolved through database records or allowlisted cleaned directories.

## Testing

Run:

```powershell
python -m pytest -q
```

Tests cover application startup, upload validation, CSV/Excel reads, quality analysis, cleaning preservation, anomaly detection, and file exports.
