"""Independent Sprint 02 experience and simulated personality acceptance."""
import pathlib
import sqlite3
import tempfile
import unittest
from sprint2_experience import Store

class Acceptance(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(prefix="LunaS2Experience-")
        self.db=pathlib.Path(self.tmp.name)/"synthetic.sqlite"
        def sql(q,*args):
            c=sqlite3.connect(self.db)
            c.row_factory=sqlite3.Row
            try:
                with c:return [dict(r) for r in c.execute(q,args)]
            finally:c.close()
        self.sql=sql
        self.store=Store(sql,clock=lambda:12345)
    def tearDown(self):self.tmp.cleanup()
    def add(self, passed=True, elapsed_ms=100, scope="fixture-A", predicted=True):
        return self.store.record(scope,"reasoning","decompose","typed_exact",passed,predicted,elapsed_ms)
    def test_optin_and_recall(self):
        self.assertFalse(self.store.settings()["learning"])
        self.assertIsNone(self.add())
        self.assertEqual(self.store.review("fixture-A"),[])
        self.store.configure(learning=True)
        self.assertIsNotNone(self.add(True,100))
        x=self.store.recall("fixture-A","reasoning")[0]
        self.assertFalse(x["promotion_eligible"])
        self.add(True,60)
        x=self.store.recall("fixture-A","reasoning")[0]
        self.assertTrue(x["promotion_eligible"])
        self.assertEqual(x["observed_latency_change_ms"],-40)
        self.assertEqual(x["prediction_accuracy"],1)
        self.add(False,50)
        x=self.store.recall("fixture-A","reasoning")[0]
        self.assertFalse(x["promotion_eligible"])
        self.assertEqual(x["failures"],1)
        self.assertAlmostEqual(x["pass_rate"],.667)
        self.assertAlmostEqual(x["prediction_accuracy"],.667)
        self.store.configure(learning=False)
        self.assertEqual(self.store.recall("fixture-A","reasoning"),[])
        self.assertIsNone(self.add())
        self.assertEqual(len(self.store.review("fixture-A")),3)
    def test_scope_persistence_and_control(self):
        self.store.configure(learning=True,emotion=True,tone="warm")
        ida=self.add(scope="synthetic-A-private-scope")
        idb=self.add(scope="synthetic-B-private-scope")
        reopened=Store(self.sql)
        self.assertTrue(reopened.settings()["learning"])
        self.assertEqual(reopened.settings()["tone"],"warm")
        self.assertEqual([r["id"] for r in reopened.review("synthetic-A-private-scope")],[ida])
        self.assertFalse(reopened.delete("synthetic-A-private-scope",idb))
        self.assertTrue(reopened.delete("synthetic-A-private-scope",ida))
        self.assertEqual(reopened.review("synthetic-A-private-scope"),[])
        self.assertEqual(len(reopened.review("synthetic-B-private-scope")),1)
        self.assertNotIn(b"synthetic-A-private-scope", self.db.read_bytes())
        self.assertNotIn(b"synthetic-B-private-scope", self.db.read_bytes())
        with self.assertRaises(PermissionError):reopened.clear("synthetic-B-private-scope")
        self.assertEqual(reopened.clear("synthetic-B-private-scope",confirmed=True),1)
    def test_failed_prediction_and_separate_provenance(self):
        self.store.configure(learning=True)
        self.add(False,predicted=False)
        self.store.record("fixture-A","reasoning","decompose","test_suite",True,True,10)
        rows=self.store.recall("fixture-A","reasoning")
        self.assertEqual(len(rows),2)
        self.assertTrue(all(r["samples"]==1 for r in rows))
        self.assertTrue(all(r["prediction_accuracy"]==1 for r in rows))
        self.assertFalse(any(r["promotion_eligible"] for r in rows))
        self.assertTrue(all(r["observed_latency_change_ms"] is None for r in rows))
        self.assertTrue(all(r["observed_at"]==12345 for r in self.store.review("fixture-A")))
    def test_strict_fields_and_personality(self):
        self.store.configure(learning=True)
        with self.assertRaises(ValueError):self.store.record("fixture-A","reasoning","api_key=private","typed_exact",True)
        with self.assertRaises(ValueError):self.store.record("fixture-A","reasoning","direct","model_claim",True)
        with self.assertRaises(ValueError):self.store.record("fixture-A","reasoning","direct","typed_exact","true")
        with self.assertRaises(ValueError):self.store.configure(learning="true")
        with self.assertRaises(ValueError):self.store.configure(rest_minutes=1)
        self.assertEqual(self.store.review("fixture-A"),[])
        s=self.store.signal()
        self.assertFalse(s["simulated"])
        self.assertIsNone(s["proactive_prompt"])
        self.store.configure(emotion=True,curiosity=True,proactive=True,rest_minutes=15,tone="brief")
        x=self.store.signal(active=True,failures=1,elapsed_seconds=900)
        self.assertIn("Simulated caution",x["state"])
        self.assertEqual(x["tone"],"brief")
        self.assertTrue(x["rest_due"])
        self.assertIn("Pause",x["proactive_prompt"])
        self.assertTrue(x["signal_only"])
        self.assertNotIn("feelings", x["state"])
        self.store.configure(proactive=False,emotion=False)
        self.assertFalse(self.store.signal()["simulated"])
        self.assertIsNone(self.store.signal()["proactive_prompt"])

if __name__=="__main__":unittest.main(verbosity=2)
