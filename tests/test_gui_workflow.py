"""Verify bounded GUI data previews, background-job reporting, and responsive sizing."""
import ast
import csv
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from gui.workflow import ROOT, csv_page, preview_csv


class GuiWorkflowTests(unittest.TestCase):
    def test_csv_preview_preserves_quoted_multiline_and_unicode_fields(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'test.csv'
            records = [['first, value', 'two\nlines'], ['litres', 'µ'], ['third', 'last']]
            with path.open('w', newline='', encoding='utf-8-sig') as stream:
                writer = csv.writer(stream)
                writer.writerow(['quantity', 'value'])
                writer.writerows(records)
            header, rows, truncated = preview_csv(path, limit=2)
            self.assertEqual(header, ['quantity', 'value'])
            self.assertEqual(rows, records[:2])
            self.assertTrue(truncated)
            header, rows, truncated = preview_csv(path, limit=3)
            self.assertEqual(rows, records)
            self.assertFalse(truncated)

    def test_worker_reports_failure_instead_of_success_for_missing_archive(self):
        # No network request, source extraction or project-data mutations.
        result = subprocess.run(
            [sys.executable, str(ROOT / 'gui/workflow.py'), 'archive'],
            cwd=ROOT, capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('FAILED:', result.stderr)
        self.assertNotIn('completed successfully', result.stdout)


class GuidedViewTests(unittest.TestCase):
    def test_card_labels_use_the_card_background(self):
        from gui.app import FuelApp
        parent = Mock()
        parent.cget.return_value = 'Card.TFrame'
        with patch('gui.app.ttk.Label') as label:
            FuelApp.label(SimpleNamespace(), parent, 'Supporting text')
            self.assertEqual(label.call_args.kwargs['style'], 'CardBody.TLabel')
            FuelApp.label(SimpleNamespace(), parent, 'Title', heading=True)
            self.assertEqual(label.call_args.kwargs['style'], 'CardHeading.TLabel')

    def test_desktop_callbacks_have_callable_handlers(self):
        # Resolve handlers without opening a display, so omitted callbacks are
        # caught even in a headless environment.
        from gui import app
        tree = ast.parse((ROOT / 'gui/app.py').read_text(encoding='utf-8'))
        for definition in (node for node in tree.body if isinstance(node, ast.ClassDef)):
            cls = getattr(app, definition.name)
            for call in (node for node in ast.walk(definition) if isinstance(node, ast.Call)):
                callbacks = [item.value for item in call.keywords if item.arg == 'command']
                callbacks.append(call.func)
                for callback in callbacks:
                    if (isinstance(callback, ast.Attribute)
                            and isinstance(callback.value, ast.Name)
                            and callback.value.id == 'self'):
                        with self.subTest(widget=definition.name, handler=callback.attr):
                            self.assertTrue(callable(getattr(cls, callback.attr, None)))

    def test_stop_requests_cancellation_and_marks_the_job_stopped(self):
        from gui.app import FuelApp
        state = SimpleNamespace(busy=True, stopped=False, process=object(), status=Mock())
        with patch('gui.app.stop_process') as cancel:
            FuelApp.stop(state)
        self.assertTrue(state.stopped)
        cancel.assert_called_once_with(state.process)
        self.assertIn('Stopping', state.status.set.call_args.args[0])

    def test_paging_does_not_skip_or_duplicate_csv_records(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'readings.csv'
            expected = [[str(i), 'quoted, value\nnext line'] for i in range(7)]
            with path.open('w', newline='', encoding='utf-8') as stream:
                writer = csv.writer(stream)
                writer.writerow(['number', 'text'])
                writer.writerows(expected)
            combined = []
            for page in range(3):
                header, records, more = csv_page(path, page, size=3)
                self.assertEqual(header, ['number', 'text'])
                self.assertEqual(more, page < 2)
                combined.extend(records)
            self.assertEqual(combined, expected)

    def test_custom_inputs_do_not_display_another_folders_results(self):
        from gui.presentation import comparison_is_current
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            custom = root / 'my readings'
            self.assertFalse(comparison_is_current(custom, root))
            self.assertTrue(comparison_is_current(root / 'data/collected', root))
            (root / 'outputs').mkdir()
            (root / 'outputs/gui_run.json').write_text(
                json.dumps({'collected_dir': str(custom)}), encoding='utf-8')
            self.assertTrue(comparison_is_current(custom, root))
            self.assertFalse(comparison_is_current(root / 'data/collected', root))

    def test_invalid_numeric_summary_does_not_become_an_answer_card(self):
        from gui.presentation import read_summary
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'summary.csv'
            path.write_text('quantity,value,unit\nEstimated fuel,nan,L\n', encoding='utf-8')
            with self.assertRaises(ValueError):
                read_summary(path)

    def test_window_and_views_fit_without_vertical_overflow_or_crushed_footers(self):
        import tkinter as tk
        from gui.app import FuelApp, usable_work_area
        from gui.manual_data import load_baseline

        try:
            app = FuelApp()
        except tk.TclError as error:
            raise unittest.SkipTest(f'Tk display unavailable: {error}') from error

        try:
            app.update()
            _, _, work_w, work_h = usable_work_area(app)
            self.assertLessEqual(app.winfo_width(), work_w)
            self.assertLessEqual(app.winfo_height(), work_h)
            self.assertFalse(any(isinstance(child, tk.Canvas) for child in app.manual.winfo_children()))

            app.manual.baseline = load_baseline('ved')
            app.manual.active_key = ('ved', '')
            app.manual.additions = [dict(after_s=60, speed_kmh=30, rate_lph=2)]
            app.manual.recalculate()

            for geom in ['1137x635', '1280x752', '1920x1000']:
                app.geometry(geom)
                app.update()
                footer = app.winfo_children()[2]
                self.assertGreater(footer.winfo_height(), 20, f'Root footer crushed at {geom}')

                for i in range(app.tabs.index('end')):
                    app.tabs.select(i)
                    app.update()
                    tab_name = app.tabs.tab(i, 'text')
                    tab_widget = app.nametowidget(app.tabs.select())
                    self.assertLessEqual(
                        tab_widget.winfo_reqheight(), tab_widget.winfo_height(),
                        f'Tab {tab_name} overflowed vertically at {geom}')

                    if tab_name == 'Real data':
                        for j in range(app.real_tabs.index('end')):
                            app.real_tabs.select(j)
                            app.update()
                            sub_name = app.real_tabs.tab(j, 'text')
                            sub_widget = app.nametowidget(app.real_tabs.select())
                            self.assertLessEqual(
                                sub_widget.winfo_reqheight(), sub_widget.winfo_height(),
                                f'Real->{sub_name} overflowed vertically at {geom}')
                            if sub_name == 'Graphs':
                                app.real_graphs.render()
                                app.update()
                                if app.real_graphs.photo is not None:
                                    self.assertLessEqual(
                                        app.real_graphs.photo.width(),
                                        app.real_graphs.canvas.winfo_width())
                                    self.assertLessEqual(
                                        app.real_graphs.photo.height(),
                                        app.real_graphs.canvas.winfo_height())
                                    self.assertFalse(app.real_graphs.sy.winfo_ismapped())
                                    self.assertFalse(app.real_graphs.sx.winfo_ismapped())
                            elif sub_name == 'Data & tables':
                                table_footer = sub_widget.winfo_children()[3]
                                self.assertGreater(table_footer.winfo_height(), 20)

                    elif tab_name == 'Tools':
                        for j in range(app.tool_tabs.index('end')):
                            app.tool_tabs.select(j)
                            app.update()
                            sub_name = app.tool_tabs.tab(j, 'text')
                            sub_widget = app.nametowidget(app.tool_tabs.select())
                            self.assertLessEqual(
                                sub_widget.winfo_reqheight(), sub_widget.winfo_height(),
                                f'Tools->{sub_name} overflowed vertically at {geom}')
                            if sub_name == 'Source records':
                                table_footer = sub_widget.winfo_children()[3]
                                self.assertGreater(table_footer.winfo_height(), 20)
        finally:
            app.destroy()


if __name__ == '__main__':
    unittest.main()
