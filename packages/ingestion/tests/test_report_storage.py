import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path

from indusense_ingestion.ingestion import PARIS
from indusense_ingestion.report_storage import comparable_report, save_report


class ReportStorageTests(unittest.TestCase):
    def test_only_execution_metadata_is_ignored(self):
        report = (
            "# Rapport\n- Source: source.csv\n- Filsize: 10 o\n"
            "- ProcessBeginAt: 12:00:00\n- ProcessEndAt: 12:00:01\n"
            "- Date: 2026-11-20 (Europe/Paris)\n- Rows Number: 2\n"
            "\n## Observations\n- Date: valeur métier\n"
        )
        later = report.replace("12:00:00", "13:00:00").replace("12:00:01", "13:00:02").replace("2026-11-20", "2026-11-21")
        self.assertEqual(comparable_report(report), comparable_report(later))
        for old, new in (("source.csv", "other.csv"), ("10 o", "11 o"), ("Number: 2", "Number: 3"), ("valeur métier", "autre anomalie")):
            with self.subTest(change=new):
                self.assertNotEqual(comparable_report(report), comparable_report(report.replace(old, new)))

    def test_report_names_are_matched_exactly(self):
        with tempfile.TemporaryDirectory() as output:
            root = Path(output)
            start = datetime(2026, 11, 20, 12, tzinfo=PARIS)
            first, created = save_report("# Rapport\n", root=root, stem="line[1]", begin=start)
            self.assertTrue(created)
            # Un nom proche plus récent ne doit pas masquer le dernier rapport.
            save_report("# Autre rapport\n", root=root, stem="line[1]_extra", begin=start + timedelta(days=1))
            reused, created = save_report("# Rapport\n", root=root, stem="line[1]", begin=start + timedelta(days=2))
            self.assertEqual(reused, first)
            self.assertFalse(created)


if __name__ == "__main__":
    unittest.main()
