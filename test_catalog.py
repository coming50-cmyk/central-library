import sqlite3
import unittest

from catalog import connect, run


class CatalogTests(unittest.TestCase):
    def setUp(self):
        self.db = connect(":memory:")
        self.addCleanup(self.db.close)
        run(self.db, "owner", "register", name="render", team="studio", ttl=60, now=1)

    def test_new_service_needs_an_observation(self):
        self.assertEqual(run(self.db, "reader", "stale")[0]["status"], "unknown")

    def test_ttl_and_health_are_independent(self):
        run(self.db, "operator", "check", name="render", status="down", now=10)
        self.assertFalse(run(self.db, "reader", "stale", now=69))
        self.assertEqual(run(self.db, "reader", "stale", now=70)[0]["status"], "down")

    def test_last_event_wins_ties(self):
        for at, status in [(8, "ok"), (8, "down"), (6, "degraded")]:
            run(self.db, "operator", "check", name="render", status=status, now=at)
        self.assertEqual(run(self.db, "reader", "list")[0]["status"], "down")
        self.assertEqual(len(run(self.db, "owner", "history")), 4)

    def test_denied_actions_leave_no_events(self):
        for role, action in [("reader", "check"), ("operator", "register"),
                             ("operator", "history"), ("guest", "list")]:
            with self.assertRaises(PermissionError):
                run(self.db, role, action)
        self.assertEqual(len(run(self.db, "owner", "history")), 1)

    def test_reject_unknown_or_duplicate_services(self):
        with self.assertRaises(sqlite3.IntegrityError):
            run(self.db, "operator", "check", name="other", status="ok")
        with self.assertRaises(sqlite3.IntegrityError):
            run(self.db, "owner", "register", name="render", team="staff", ttl=2)
        self.assertEqual(len(run(self.db, "owner", "history")), 1)

    def test_reject_free_text_and_invalid_ttl(self):
        for name, ttl in [("raw notes", 120), ("preview", 0), ("preview", -1)]:
            with self.assertRaises(ValueError):
                run(self.db, "owner", "register", name=name, team="studio", ttl=ttl)
