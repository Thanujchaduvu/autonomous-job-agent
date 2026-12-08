import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

import main
from agent import graph
from agent.nodes import email_node, filter_node, hr_drip_node, report_node
from config import Config
from dashboard.app import app
from database.db_manager import DBManager
from tools import email_sender


class WorkflowTests(TestCase):
    def test_dry_run_previews_are_exported_and_can_be_processed_live(self):
        job = {
            "job_url": "https://jobs.example.org/1?a=1&b=2",
            "job_title": "Python Developer",
            "company": "Example & Co",
            "location": "Remote",
            "portal": "remoteok",
            "job_description": None,
        }
        original_dir = Path.cwd()
        with TemporaryDirectory() as directory, patch.multiple(
            Config, DB_PATH="test.db", GEMINI_API_KEY="", SCORE_THRESHOLD=0,
            WHITELIST_KEYWORDS=[], BLACKLIST_KEYWORDS=[],
        ):
            os.chdir(directory)
            try:
                Path("data").mkdir()
                Path("data/user_profile.json").write_text('{"name":"Test Candidate","skills":["Python"]}', encoding="utf-8")
                Path("data/hr_contacts.csv").write_text("email,name\nhr@example.org,Test\n", encoding="utf-8")
                with (
                    patch.object(graph, "scrape_node", return_value={"raw_jobs": [job, job], "total_scraped": 2}),
                    patch.object(email_node, "discover_hr_email", return_value=("jobs@example.org", "fixture")),
                    patch.object(hr_drip_node, "has_valid_mx", return_value=True),
                    patch.object(report_node, "check_inbox_replies") as inbox,
                    patch.object(email_sender.smtplib, "SMTP_SSL") as smtp,
                    patch.object(Config, "REPORT_RECIPIENT_EMAIL", "reports@example.org"),
                ):
                    result = graph.build_graph().invoke(graph.get_initial_state())
                inbox.assert_not_called()
                smtp.assert_not_called()
                self.assertEqual(result["total_new"], 1)
                self.assertEqual(result["total_applied"], 1)
                self.assertEqual(result["total_emailed"], 1)
                self.assertEqual(result["drip_emails_sent"], 1)
                pdf = Path(result["application_results"][0]["tailored_resume_path"])
                self.assertTrue(pdf.read_bytes().startswith(b"%PDF"))
                self.assertIn("Example &amp; Co", result["report_html"])
                self.assertEqual(DBManager().get_recent_stats(), [])
                self.assertEqual(DBManager().get_pending_drip_contacts()[0]["status"], "pending")

                client = app.test_client()
                for url in ("/", "/api/metrics", "/api/jobs", "/api/apply-links", "/export/apply-links.csv"):
                    with self.subTest(url=url):
                        self.assertEqual(client.get(url).status_code, 200)
                self.assertEqual(client.get("/api/jobs").json[0]["status"], "preview")
                self.assertEqual(client.get("/api/metrics").json["overall"]["total_applied"], 0)
                self.assertIn(job["job_url"], client.get("/export/apply-links.csv").get_data(as_text=True))

                live_state = {"dry_run": False, "raw_jobs": [job, job]}
                self.assertEqual(filter_node.filter_node(live_state)["total_new"], 1)
                self.assertEqual(filter_node.filter_node(live_state)["total_new"], 0)
            finally:
                os.chdir(original_dir)

    def test_scheduler_only_mode_starts_blocking_scheduler(self):
        with (
            patch("sys.argv", ["main.py", "--no-dashboard", "--dry-run"]),
            patch.object(main, "setup_logging"),
            patch.object(main, "BlockingScheduler") as scheduler,
        ):
            main.main()
        scheduler.return_value.start.assert_called_once()
        self.assertEqual(scheduler.return_value.add_job.call_args.kwargs["kwargs"], {"dry_run": True})

    def test_headless_run_propagates_pipeline_failure(self):
        with (
            patch("sys.argv", ["main.py", "--run-now", "--no-dashboard", "--dry-run"]),
            patch.object(main, "setup_logging"),
            patch.object(main, "run_pipeline", return_value=False),
        ):
            self.assertEqual(main.main(), 1)
