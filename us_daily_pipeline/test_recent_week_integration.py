"""Recent-week retrospective numbers survive daily digest, immutable archive, and broadcast."""
import datetime as dt
import json
import pathlib
import sys
import tempfile
import unittest

sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
import test_phase5_mixed_research_digest as fixture
import test_phase8_publish_recent_week as weekly_fixture
import phase5_mixed_research_digest as digest
import phase5_research_archive as archive
import phase6_forward_seal as seal
import phase7_signal_broadcast as broadcast

class WeekArchiveIntegrationTests(unittest.TestCase):
    def test_weekly_research_survives_archive_and_issue_text(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=pathlib.Path(tmp)
            folder,audit,items,excluded=fixture.fixture(root)
            fixture.store(folder,audit,items,excluded)
            weekly=weekly_fixture.packet()["recent_week_event_study"]
            weekly["input_shards"]=1
            weekly["source_cohort_sha256"]=audit["cohort_sha256"]
            weekly["frozen_engine_sha256"]=audit["model_engine_sha256"]
            (folder/"recent_week_event_study.json").write_text(json.dumps(weekly))
            report=digest.build(root,check_reference=False)
            markdown=(folder/"phase5_mixed_research_report.md").read_text()
            self.assertIn("近一周已成熟的5日持有事件成绩",markdown)
            self.assertIn("5日平均净收益",markdown)
            archive.archive(root)
            evidence=json.loads((folder/"phase5_research_archive_audit.json").read_text())
            packet,sha=seal.read_research(root,evidence)
            self.assertEqual(packet["recent_week_event_study"]["market_session"],report["market_session"])
            result=broadcast.prepare(root,now=dt.datetime(2026,10,13,4,tzinfo=dt.timezone.utc))
            self.assertTrue(result["publish_issue"])
            issue=(root/"output"/"broadcast"/"broadcast_message.md").read_text()
            self.assertIn("近一周已成熟的5日持有事件成绩",issue)
            self.assertIn("Minervini SEPA",issue)

    def test_unmatched_weekly_cohort_fails_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=pathlib.Path(tmp)
            folder,audit,items,excluded=fixture.fixture(root)
            fixture.store(folder,audit,items,excluded)
            weekly=weekly_fixture.packet()["recent_week_event_study"]
            weekly["input_shards"]=32
            (folder/"recent_week_event_study.json").write_text(json.dumps(weekly))
            with self.assertRaisesRegex(ValueError,"misrepresented weekly outcomes"):
                digest.build(root,check_reference=False)

if __name__=="__main__":
    unittest.main()
