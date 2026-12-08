from datetime import date, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory

from dashboard.app import app
from database.db_manager import DBManager


demo_directory = TemporaryDirectory(prefix="job-agent-demo-")
db_path = Path(demo_directory.name) / "demo.db"
app.config.update(DASHBOARD_DB_PATH=db_path, DASHBOARD_DEMO=True)
db = DBManager(db_path)

sample_jobs = [
    ("Backend Python Engineer", "Juniper Labs", "LinkedIn", "applied", 9.3),
    ("Machine Learning Developer", "Morrow Systems", "RemoteOK", "new", 8.8),
    ("Frontend Engineer", "Forma Studio", "LinkedIn", "preview", 8.4),
    ("Data Platform Engineer", "Canopy Analytics", "Wellfound", "email_sent", 8.2),
    ("Applied AI Engineer", "Fieldwork", "Naukri", "manual_required", 7.9),
    ("Software Engineer", "Aster", "WeWorkRemotely", "new", 7.6),
]
for index, (title, company, portal, status, score) in enumerate(sample_jobs, start=1):
    job_url = f"https://example.org/jobs/{index}"
    db.insert_job({
        "job_url": job_url,
        "job_title": title,
        "company": company,
        "portal": portal,
        "location": "Remote",
        "status": status,
        "relevance_score": score,
    })
    if status == "email_sent":
        db.update_job_status(db.compute_job_hash(job_url), status, hr_email="hiring@example.org", email_sent=1)

today = date.today()
for offset, new_jobs in enumerate([4, 8, 6, 9, 5, 11, 7]):
    db.upsert_daily_stats(
        total_scraped=new_jobs + 3,
        total_new=new_jobs,
        total_applied=new_jobs // 4,
        total_emailed=new_jobs // 3,
        total_failed=0,
        run_time_seconds=12,
        date_str=(today - timedelta(days=6 - offset)).isoformat(),
    )
