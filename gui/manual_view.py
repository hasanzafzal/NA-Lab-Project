"""Interactive manual extensions of recorded journeys, isolated from real results."""
import csv
import io
import queue
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from tkinter.scrolledtext import ScrolledText

from gui.manual_data import extend, export_test, load_baseline
from gui.presentation import CASE_NAMES


class ManualTestView(ttk.Frame):
    def __init__(self, parent, collected, mono_font='TkFixedFont'):
        super().__init__(parent, padding=(14, 10))
        self.collected = collected
        self.mono_font = mono_font
        self.baseline = self.result = None
        self.additions = []
        self.cache = {}
        self.active_key = None
        self.events = queue.Queue()
        self.loading = False
        self.choice = tk.StringVar(value=CASE_NAMES['opel'])
        self.after_s = tk.StringVar(value='60')
        self.speed = tk.StringVar(value='0')
        self.rate = tk.StringVar(value='1')
        self.new_session = tk.BooleanVar(value=False)
        self.status = tk.StringVar(value='Choose an example, then load its recorded readings.')
        self.page = 0
        self.columnconfigure(0, weight=1)
        self.rowconfigure(5, weight=1)
        self.build()
        self.after(100, self.poll)

    def build(self):
        top = ttk.Frame(self)
        top.grid(row=0, column=0, sticky='ew')
        ttk.Label(top, text='Manual test', style='Heading.TLabel').pack(side='left', padx=(0, 12))
        ttk.Label(top, text='Example:').pack(side='left', padx=(0, 6))
        self.selector = ttk.Combobox(
            top, textvariable=self.choice, values=list(CASE_NAMES.values()),
            state='readonly', width=28)
        self.selector.pack(side='left')
        self.selector.bind('<<ComboboxSelected>>', lambda e: self.change_case())
        self.load_button = ttk.Button(
            top, text='Load original readings', command=self.load, style='Primary.TButton')
        self.load_button.pack(side='right')

        ttk.Label(
            self,
            text='Extend an in-memory copy of the recorded journey (original CSVs and Real data results stay unchanged).',
            style='Muted.TLabel', wraplength=920).grid(row=1, column=0, sticky='ew', pady=(4, 4))

        metrics = ttk.Frame(self)
        metrics.grid(row=2, column=0, sticky='ew', pady=(2, 6))
        self.values = []
        for i, title in enumerate(['Original estimated fuel', 'Fuel added by your readings', 'Combined estimated fuel']):
            metrics.columnconfigure(i, weight=1, uniform='manual')
            card = ttk.Frame(metrics, style='Card.TFrame', padding=(10, 6))
            card.grid(row=0, column=i, sticky='nsew', padx=(0 if i == 0 else 6, 0))
            ttk.Label(card, text=title, style='CardBody.TLabel').pack(anchor='w')
            label = ttk.Label(card, text='—', style='Number.TLabel')
            label.pack(anchor='w', pady=(2, 0))
            self.values.append(label)

        panel = ttk.Frame(self, style='Card.TFrame', padding=(10, 8))
        panel.grid(row=3, column=0, sticky='ew', pady=(0, 4))
        panel.columnconfigure(0, weight=1)

        form = ttk.Frame(panel, style='CardInner.TFrame')
        form.grid(row=0, column=0, sticky='ew')
        self.inputs = []
        fields = [
            ('Seconds after previous reading', self.after_s),
            ('Speed (km/h)', self.speed),
            ('Fuel rate (L/h)', self.rate),
        ]
        for i, (label, variable) in enumerate(fields):
            ttk.Label(form, text=label, style='CardBody.TLabel').grid(
                row=0, column=i, sticky='w', padx=(0, 12))
            entry = ttk.Entry(form, textvariable=variable, width=18)
            entry.grid(row=1, column=i, sticky='ew', padx=(0, 12), pady=(2, 0))
            entry.bind('<Return>', lambda e: self.add())
            form.columnconfigure(i, weight=1)
            self.inputs.append(entry)
        self.add_button = ttk.Button(
            form, text='Add reading + recalculate', command=self.add, style='Primary.TButton')
        self.add_button.grid(row=1, column=3, sticky='ew', pady=(2, 0))

        controls = ttk.Frame(panel, style='CardInner.TFrame')
        controls.grid(row=1, column=0, sticky='ew', pady=(6, 0))
        self.session_check = ttk.Checkbutton(
            controls,
            text='Start a new logging session (exclude gap)',
            variable=self.new_session,
            style='Card.TCheckbutton')
        self.session_check.pack(side='left')
        self.export_button = ttk.Button(controls, text='Save CSV…', command=self.export)
        self.export_button.pack(side='right')
        self.clear_button = ttk.Button(controls, text='Clear manual', command=self.clear)
        self.clear_button.pack(side='right', padx=(0, 6))
        self.undo_button = ttk.Button(controls, text='Undo last', command=self.undo)
        self.undo_button.pack(side='right', padx=(0, 6))
        self.bulk_button = ttk.Button(controls, text='Paste several…', command=self.bulk)
        self.bulk_button.pack(side='right', padx=(0, 6))

        self.context = ttk.Label(self, style='Small.TLabel', wraplength=920)
        self.context.grid(row=4, column=0, sticky='ew', pady=(0, 4))

        self.tabs = ttk.Notebook(self)
        self.tabs.grid(row=5, column=0, sticky='nsew')
        self.table_added = self.make_table('Your added readings')
        self.table_all = self.make_table('All readings: original + manual')

        footer = ttk.Frame(self)
        footer.grid(row=6, column=0, sticky='ew', pady=(4, 0))
        footer.columnconfigure(2, weight=1)
        self.previous = ttk.Button(footer, text='← Previous page', command=lambda: self.move(-1))
        self.previous.grid(row=0, column=0, sticky='w')
        self.next = ttk.Button(footer, text='Next page →', command=lambda: self.move(1))
        self.next.grid(row=0, column=1, sticky='w', padx=(6, 0))
        ttk.Label(footer, textvariable=self.status, style='Small.TLabel', wraplength=640).grid(
            row=0, column=2, sticky='ew', padx=(10, 0))

        self.tabs.bind('<<NotebookTabChanged>>', lambda e: self.change_table())
        self.enable(False)

    def make_table(self, title):
        frame = ttk.Frame(self.tabs)
        self.tabs.add(frame, text=title)
        frame.columnconfigure(0, weight=1)
        frame.rowconfigure(0, weight=1)
        columns = [
            'origin', 'segment', 'time_s', 'time_h',
            'speed_kmh', 'rate_lph', 'interval_h', 'contribution_l',
        ]
        titles = [
            'Reading source', 'Session', 'Elapsed seconds', 'Elapsed hours',
            'Speed (km/h)', 'Fuel rate (L/h)', 'Interval (hours)', 'Fuel contribution (L)',
        ]
        widths = [115, 75, 120, 120, 105, 110, 120, 140]
        table = ttk.Treeview(frame, columns=columns, show='headings', height=1)
        for key, text, width in zip(columns, titles, widths):
            table.heading(key, text=text)
            table.column(key, width=width, minwidth=70, stretch=True)
        table.grid(row=0, column=0, sticky='nsew')
        sy = ttk.Scrollbar(frame, command=table.yview)
        sx = ttk.Scrollbar(frame, orient='horizontal', command=table.xview)
        sy.grid(row=0, column=1, sticky='ns')
        sx.grid(row=1, column=0, sticky='ew')
        table.configure(yscrollcommand=sy.set, xscrollcommand=sx.set)
        table.tag_configure('manual', background='#e5f1f8')
        return table

    def key(self):
        case = next(key for key, name in CASE_NAMES.items() if name == self.choice.get())
        return (case, str(self.collected()) if case == 'opel' else '')

    def enable(self, enabled):
        state = 'normal' if enabled else 'disabled'
        for widget in [
            *self.inputs, self.add_button, self.session_check,
            self.undo_button, self.clear_button, self.bulk_button, self.export_button,
        ]:
            widget.configure(state=state)
        self.previous.configure(state='disabled')
        self.next.configure(state='disabled')

    def change_case(self):
        self.baseline = self.result = None
        self.additions = []
        self.active_key = None
        self.enable(False)
        for value in self.values:
            value.configure(text='—')
        self.context.configure(text='')
        self.table_added.delete(*self.table_added.get_children())
        self.table_all.delete(*self.table_all.get_children())
        self.status.set('Load this example. Each example keeps its own manual readings during this app session.')

    def load(self):
        if self.loading:
            return
        key = self.key()
        if key in self.cache:
            self.baseline, self.additions = self.cache[key]
            self.active_key = key
            self.recalculate()
            return
        self.change_case()
        self.loading = True
        self.load_button.configure(state='disabled')
        self.selector.configure(state='disabled')
        self.enable(False)
        self.status.set('Loading and checking the original recorded readings…')

        def work():
            try:
                self.events.put(('loaded', key, load_baseline(key[0], key[1] or None)))
            except Exception as error:
                self.events.put(('error', key, str(error)))

        threading.Thread(target=work, daemon=True).start()

    def poll(self):
        try:
            kind, key, value = self.events.get_nowait()
        except queue.Empty:
            pass
        else:
            self.loading = False
            self.load_button.configure(state='normal')
            self.selector.configure(state='readonly')
            if kind == 'error':
                self.status.set('Could not load this dataset.')
                messagebox.showerror('Could not load readings', value, parent=self)
            else:
                self.baseline = value
                self.additions = []
                self.active_key = key
                self.recalculate()
        self.after(100, self.poll)

    def recalculate(self):
        self.result = extend(self.baseline, self.additions)
        self.cache[self.active_key] = (self.baseline, list(self.additions))
        self.enable(True)
        metrics = [self.baseline['fuel_l'], self.result['additional_fuel_l'], self.result['fuel_l']]
        for label, value in zip(self.values, metrics):
            label.configure(text=f'{value:.6f} L')
        tail = self.result['records'][-1]
        text = (f"{self.baseline['count']:,} original + {len(self.additions)} manual = {self.result['count']:,} readings. "
                f"Last point: {tail['time_s']:.6f} s ({tail['time_h']:.6f} h), session {tail['segment']}. "
                f"Combined distance: {self.result['distance_km']:.6f} km.")
        if self.baseline['original_refill_l'] is not None:
            text += (f" Original refill ({self.baseline['original_refill_l']:.2f} L) belongs to the original period; "
                     'extending the journey requires a new refill for purchase comparison.')
        self.context.configure(text=text)
        self.page = 0
        self.show_rows()

    def add(self):
        if not self.baseline:
            return
        entry = dict(
            after_s=self.after_s.get(),
            speed_kmh=self.speed.get(),
            rate_lph=self.rate.get(),
            new_session=self.new_session.get(),
        )
        try:
            extend(self.baseline, [*self.additions, entry])
        except (ValueError, KeyError, OverflowError) as error:
            messagebox.showerror('Check the new reading', str(error), parent=self)
            return
        self.additions.append(entry)
        self.new_session.set(False)
        self.tabs.select(0)
        self.recalculate()

    def undo(self):
        if self.additions:
            self.additions.pop()
            self.recalculate()

    def bulk(self):
        if not self.baseline:
            return
        dialog = tk.Toplevel(self)
        dialog.title('Add several manual readings')
        dialog.geometry('620x400')
        dialog.minsize(480, 320)
        dialog.transient(self.winfo_toplevel())
        frame = ttk.Frame(dialog, padding=16)
        frame.pack(fill='both', expand=True)
        ttk.Label(
            frame,
            text='One reading per line: seconds after previous, speed km/h, fuel rate L/h',
            wraplength=560).pack(anchor='w')
        ttk.Label(
            frame,
            text='Example: 60,30,2\nAll pasted rows continue the current last session.',
            style='Muted.TLabel', wraplength=560).pack(anchor='w', pady=8)
        text = ScrolledText(frame, height=10, font=(self.mono_font, 10))
        text.pack(fill='both', expand=True)

        def apply():
            entries = []
            try:
                for line, row in enumerate(csv.reader(io.StringIO(text.get('1.0', 'end'))), 1):
                    if not row or all(not value.strip() for value in row):
                        continue
                    if len(row) != 3:
                        raise ValueError(f'Line {line}: enter exactly three comma-separated values.')
                    entries.append(dict(after_s=row[0], speed_kmh=row[1], rate_lph=row[2]))
                if not entries:
                    raise ValueError('Enter at least one reading.')
                extend(self.baseline, [*self.additions, *entries])
            except (ValueError, KeyError, OverflowError) as error:
                messagebox.showerror('Check these readings', str(error), parent=dialog)
                return
            self.additions.extend(entries)
            self.tabs.select(0)
            self.recalculate()
            dialog.destroy()

        ttk.Button(
            frame, text='Add all readings + recalculate',
            command=apply, style='Primary.TButton').pack(anchor='e', pady=(12, 0))
        text.focus_set()
        dialog.grab_set()

    def change_table(self):
        self.page = 0
        self.show_rows()

    def clear(self):
        if self.baseline:
            self.additions = []
            self.recalculate()

    def move(self, delta):
        self.page = max(0, self.page + delta)
        self.show_rows()

    def show_rows(self):
        if not hasattr(self, 'previous'):
            return
        for table in [self.table_added, self.table_all]:
            table.delete(*table.get_children())
        if self.result is None:
            return
        added = self.tabs.index('current') == 0
        rows = self.result['records'][self.baseline['count']:] if added else self.result['records']
        selected = rows[self.page * 150:(self.page + 1) * 150]
        table = self.table_added if added else self.table_all
        for row in selected:
            values = [row[key] if not isinstance(row[key], float) else f'{row[key]:.9f}' for key in table['columns']]
            table.insert('', 'end', values=values, tags=('manual',) if row['origin'] == 'Manual test' else ())
        self.previous.configure(state='normal' if self.page else 'disabled')
        self.next.configure(state='normal' if len(rows) > (self.page + 1) * 150 else 'disabled')
        self.status.set(f'Showing {len(selected)} rows on page {self.page + 1}. Add another reading to recalculate immediately.')

    def export(self):
        if not self.result:
            return
        target = filedialog.asksaveasfilename(
            parent=self,
            initialfile=f'manual_test_{self.baseline["case"]}.csv',
            defaultextension='.csv',
            filetypes=[('CSV table', '*.csv')])
        if target:
            try:
                export_test(self.result, target)
            except (OSError, ValueError) as error:
                messagebox.showerror('Could not save test', str(error), parent=self)
