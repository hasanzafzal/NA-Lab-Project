"""Verify bounded GUI data previews and background-job error reporting."""
import csv
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from gui.workflow import ROOT, preview_csv


class GuiWorkflowTests(unittest.TestCase):
    def test_csv_preview_preserves_quoted_multiline_and_unicode_fields(self):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'test.csv'
            records=[['first, value','two\nlines'],['litres','µ'],['third','last']]
            with path.open('w',newline='',encoding='utf-8-sig') as stream:
                writer=csv.writer(stream)
                writer.writerow(['quantity','value'])
                writer.writerows(records)
            header, rows, truncated=preview_csv(path,limit=2)
            self.assertEqual(header,['quantity','value'])
            self.assertEqual(rows,records[:2])
            self.assertTrue(truncated)
            header, rows, truncated=preview_csv(path,limit=3)
            self.assertEqual(rows,records)
            self.assertFalse(truncated)

    def test_worker_reports_failure_instead_of_success_for_missing_archive(self):
        # No network request, source extraction or project-data mutations.
        result=subprocess.run([sys.executable,str(ROOT/'gui/workflow.py'),'archive'],
                              cwd=ROOT,capture_output=True,text=True)
        self.assertNotEqual(result.returncode,0)
        self.assertIn('FAILED:',result.stderr)
        self.assertNotIn('completed successfully',result.stdout)


if __name__=='__main__':
    unittest.main()
