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


class GuidedViewTests(unittest.TestCase):
    def test_card_labels_use_the_card_background(self):
        from types import SimpleNamespace
        from unittest.mock import Mock,patch
        from gui.app import FuelApp
        parent=Mock()
        parent.cget.return_value='Card.TFrame'
        with patch('gui.app.ttk.Label') as label:
            FuelApp.label(SimpleNamespace(),parent,'Supporting text')
            self.assertEqual(label.call_args.kwargs['style'],'CardBody.TLabel')
            FuelApp.label(SimpleNamespace(),parent,'Title',heading=True)
            self.assertEqual(label.call_args.kwargs['style'],'CardHeading.TLabel')

    def test_desktop_callbacks_have_callable_handlers(self):
        # Resolve handlers without opening a display, so omitted callbacks are
        # caught even in a headless environment.
        import ast
        from gui import app
        tree=ast.parse((ROOT/'gui/app.py').read_text())
        for definition in (node for node in tree.body if isinstance(node,ast.ClassDef)):
            cls=getattr(app,definition.name)
            for call in (node for node in ast.walk(definition) if isinstance(node,ast.Call)):
                callbacks=[item.value for item in call.keywords if item.arg=='command']
                callbacks.append(call.func)
                for callback in callbacks:
                    if (isinstance(callback,ast.Attribute) and
                            isinstance(callback.value,ast.Name) and callback.value.id=='self'):
                        with self.subTest(widget=definition.name,handler=callback.attr):
                            self.assertTrue(callable(getattr(cls,callback.attr,None)))

    def test_stop_requests_cancellation_and_marks_the_job_stopped(self):
        from types import SimpleNamespace
        from unittest.mock import Mock,patch
        from gui.app import FuelApp
        state=SimpleNamespace(busy=True,stopped=False,process=object(),status=Mock())
        with patch('gui.app.stop_process') as cancel:
            FuelApp.stop(state)
        self.assertTrue(state.stopped)
        cancel.assert_called_once_with(state.process)
        self.assertIn('Stopping',state.status.set.call_args.args[0])

    def test_paging_does_not_skip_or_duplicate_csv_records(self):
        from gui.workflow import csv_page
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'readings.csv'
            expected=[[str(i),'quoted, value\nnext line'] for i in range(7)]
            with path.open('w',newline='') as stream:
                writer=csv.writer(stream)
                writer.writerow(['number','text'])
                writer.writerows(expected)
            combined=[]
            for page in range(3):
                header,records,more=csv_page(path,page,size=3)
                self.assertEqual(header,['number','text'])
                self.assertEqual(more,page<2)
                combined.extend(records)
            self.assertEqual(combined,expected)

    def test_custom_inputs_do_not_display_another_folders_results(self):
        import json
        from gui.presentation import comparison_is_current
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)
            custom=root/'my readings'
            self.assertFalse(comparison_is_current(custom,root))
            self.assertTrue(comparison_is_current(root/'data/collected',root))
            (root/'outputs').mkdir()
            (root/'outputs/gui_run.json').write_text(json.dumps({'collected_dir':str(custom)}))
            self.assertTrue(comparison_is_current(custom,root))
            self.assertFalse(comparison_is_current(root/'data/collected',root))

    def test_invalid_numeric_summary_does_not_become_an_answer_card(self):
        from gui.presentation import read_summary
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'summary.csv'
            path.write_text('quantity,value,unit\nEstimated fuel,nan,L\n')
            with self.assertRaises(ValueError):
                read_summary(path)


if __name__=='__main__':
    unittest.main()
