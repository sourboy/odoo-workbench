"""Optional, embedded ClickHouse regression tests. No endpoints or business data."""
from importlib.util import find_spec
import os
from tempfile import TemporaryDirectory
import unittest


@unittest.skipUnless(os.environ.get("ODOO_DEV_TEST_CHDB") == "1" and find_spec("chdb"),
                     "Use ODOO_DEV_TEST_CHDB=1 in an isolated chdb environment")
class EmbeddedAnalytics(unittest.TestCase):
    def setUp(self):
        from chdb.session import Session
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.db = Session(tmp.name)
        self.addCleanup(self.db.close)

    def query(self, sql):
        return str(self.db.query(sql, "TSV")).strip()

    def test_ledger_pagination_and_column_contract(self):
        branches = "(SELECT 2 AS seq, 'b' AS label) UNION ALL (SELECT 1 AS seq, 'a' AS label)"
        # This rejection was observed on 26.11. Other engines can extend their grammar.
        if self.query("SELECT version()").startswith("26.11."):
            with self.assertRaisesRegex(Exception, r"Code: 62\b"):
                self.query(branches + " OFFSET 1 LIMIT 1")
        query = f"SELECT r.seq AS seq, r.label AS label FROM ({branches}) AS r ORDER BY seq"
        self.assertEqual([self.query(f"{query} LIMIT 1 OFFSET {i}") for i in range(3)],
                         ["1\ta", "2\tb", ""])
        self.assertEqual(str(self.db.query(query, "TSVWithNames")).splitlines()[0], "seq\tlabel")

    def test_latest_event_first_then_tombstone_and_company(self):
        self.query("CREATE TABLE events (company UInt32, doc UInt32, rev UInt64, deleted UInt8, cents Int64) "
                   "ENGINE=ReplacingMergeTree(rev) ORDER BY (company, doc)")
        self.query("INSERT INTO events VALUES (1,1,1,0,100),(1,2,1,0,50),(2,2,1,0,800)")
        self.query("INSERT INTO events VALUES (1,1,3,1,100),(1,2,2,0,40)")
        # Replay and late event. Neither a deleted document nor another company should reappear.
        self.query("INSERT INTO events VALUES (1,1,2,0,75),(1,2,2,0,40)")
        self.assertEqual(self.query("SELECT sum(cents) FROM events FINAL WHERE company=1"), "140")
        self.assertEqual(self.query("SELECT sum(cents) FROM events FINAL WHERE company=1 AND deleted=0"), "40")
        self.assertEqual(self.query("SELECT sum(cents) FROM events FINAL WHERE company=2 AND deleted=0"), "800")

    def test_two_cuts_with_reversals_and_excluded_company(self):
        for size, expected in ((2000, 178898), (40000, 3605597)):
            cut = size * 9 // 10
            total = self.query(f"""
                SELECT sum(if(i % 13 = 0, -1, 1) * (100 + toInt64(i % 97)))
                FROM (SELECT number + 1 AS i FROM numbers({size}))
                WHERE i <= {cut} AND i % 5 != 0
            """)
            self.assertEqual(int(total), expected)

    def test_accounting_date_alone_does_not_align_snapshots(self):
        # Append-only history. A later revision corrects an earlier accounting day.
        self.query("CREATE TABLE history (doc UInt32, rev UInt32, booked Date, cents Int64) ENGINE=Memory")
        self.query("INSERT INTO history VALUES (1,1,'2025-01-02',100),(2,2,'2025-01-03',50)")

        def balance(cut):
            return int(self.query(f"""
                SELECT sum(amount) FROM (
                    SELECT doc, argMax(booked, rev) AS day_at_cut, argMax(cents, rev) AS amount
                    FROM history WHERE rev <= {cut} GROUP BY doc
                ) WHERE day_at_cut >= '2025-01-01' AND day_at_cut < '2025-02-01'
            """))

        copy = balance(2)
        self.assertEqual(copy, 150)
        self.query("INSERT INTO history VALUES (1,3,'2025-01-02',80)")
        self.assertEqual(balance(3), 130)
        self.assertEqual(balance(2), copy)
        # Moving a document out of the month must not resurrect its earlier version.
        self.query("INSERT INTO history VALUES (2,4,'2025-02-01',50)")
        self.assertEqual(balance(4), 80)
        self.assertEqual(balance(3), 130)
