"""Immutability and provenance of permanent daily mixed-asset research evidence."""
import gzip
import json
import pathlib
import sys
import tempfile
import unittest

sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
import phase5_research_archive as saver
import phase5_mixed_research_digest as digest
import test_phase5_mixed_research_digest as sample

def setup(root):
    folder,audit,candidates,excluded=sample.fixture(root)
    sample.store(folder,audit,candidates,excluded)
    digest.build(root,check_reference=False)
    return folder

class ResearchArchiveTests(unittest.TestCase):
    def test_content_addressed_research_and_all_exclusions_persist(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=pathlib.Path(tmp)
            setup(root)
            evidence=saver.archive(root)
            obj=json.loads(gzip.decompress((root/evidence["archive_path"]).read_bytes()))
            self.assertEqual(obj["market_session"],"2026-10-12")
            self.assertEqual(len(obj["candidate_rows"]),1)
            self.assertEqual(len(obj["exclusion_rows"]),2)
            self.assertEqual(obj["phase5_coverage_digest"]["not_yet_in_historical_shards"],13200)
            self.assertTrue(obj["cohort_as_observed_not_historical_membership_PIT"])
            self.assertFalse(obj["orders_enabled"])
    def test_repeat_same_daily_research_event_is_byte_identical(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=pathlib.Path(tmp)
            setup(root)
            first=saver.archive(root)
            second=saver.archive(root)
            self.assertEqual(first["payload_sha256"],second["payload_sha256"])
            self.assertEqual(first["archive_path"],second["archive_path"])
    def test_source_frozen_digest_mismatch_blocks_archive(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=pathlib.Path(tmp)
            folder=setup(root)
            obj=json.loads((folder/"mixed_daily_audit.json").read_text())
            obj["cohort_sha256"]="different"
            (folder/"mixed_daily_audit.json").write_text(json.dumps(obj))
            with self.assertRaisesRegex(ValueError,"source cohort mismatch"):
                saver.archive(root)
    def test_outside_shard_provenance_cannot_be_saved(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=pathlib.Path(tmp)
            folder=setup(root)
            obj=json.loads((folder/"mixed_daily_audit.json").read_text())
            obj["probe_only"]=True
            (folder/"mixed_daily_audit.json").write_text(json.dumps(obj))
            with self.assertRaisesRegex(ValueError,"probe or trade-enabled"):
                saver.archive(root)
    def test_missing_candidates_not_published_as_completed(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=pathlib.Path(tmp)
            folder=setup(root)
            (folder/"mixed_daily_candidates.json").write_text("[]")
            with self.assertRaisesRegex(ValueError,"missing candidate rows"):
                saver.archive(root)
if __name__=="__main__":
    unittest.main()
