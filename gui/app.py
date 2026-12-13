"""A guided desktop interface. Launch: .venv/bin/python gui/app.py"""
import json
import os
from pathlib import Path
import queue
import signal
import subprocess
import sys
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from tkinter.scrolledtext import ScrolledText
import shutil

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from gui.workflow import csv_page
from gui.presentation import (CASE_NAMES, CASE_TEXT, FRIENDLY_COLUMNS,
                              comparison_is_current, read_summary, table_choices)

BG = '#f4f7fb'
SURFACE = '#ffffff'
INK = '#182c43'
MUTED = '#5c6f85'
BLUE = '#176c89'
LINE = '#dce5ef'


def child_options():
    env = os.environ.copy()
    env['PATH'] = str(Path(sys.executable).parent) + os.pathsep + env.get('PATH', '')
    return {'env': env, **({'start_new_session': True} if os.name != 'nt' else {})}


def stop_process(process):
    if process is None or process.poll() is not None:
        return
    try:
        if os.name != 'nt':
            os.killpg(process.pid, signal.SIGTERM)
        else:
            process.terminate()
    except ProcessLookupError:
        pass


class GraphView(ttk.Frame):
    """Fit and zoom saved graphs inside the app, with scrolling in both axes."""
    def __init__(self, parent):
        super().__init__(parent)
        self.paths = {}
        self.path = None
        self.original = None
        self.photo = None
        self.zoom = None
        self.resize_job = None
        self.choice = tk.StringVar()
        bar = ttk.Frame(self)
        bar.pack(fill='x', pady=(0, 8))
        self.selector = ttk.Combobox(bar, textvariable=self.choice, state='readonly')
        self.selector.pack(side='left', fill='x', expand=True)
        self.selector.bind('<<ComboboxSelected>>', lambda e: self.load())
        ttk.Button(bar, text='Fit', command=self.fit).pack(side='left', padx=(10, 3))
        ttk.Button(bar, text='−', width=3, command=lambda: self.change_zoom(.8)).pack(side='left')
        ttk.Button(bar, text='+', width=3, command=lambda: self.change_zoom(1.25)).pack(side='left', padx=3)
        ttk.Button(bar, text='Save image…', command=self.save).pack(side='left')
        frame = ttk.Frame(self)
        frame.pack(fill='both', expand=True)
        frame.rowconfigure(0, weight=1)
        frame.columnconfigure(0, weight=1)
        self.canvas = tk.Canvas(frame, background='white', highlightthickness=0)
        self.canvas.grid(row=0, column=0, sticky='nsew')
        sy = ttk.Scrollbar(frame, command=self.canvas.yview)
        sx = ttk.Scrollbar(frame, orient='horizontal', command=self.canvas.xview)
        sy.grid(row=0, column=1, sticky='ns')
        sx.grid(row=1, column=0, sticky='ew')
        self.canvas.configure(yscrollcommand=sy.set, xscrollcommand=sx.set)
        self.canvas.bind('<Configure>', self.resize)

    def set_paths(self, paths):
        self.paths = paths
        self.selector.configure(values=list(paths))
        if self.choice.get() not in paths:
            self.choice.set(next(iter(paths), ''))
        self.load()

    def load(self):
        self.path = self.paths.get(self.choice.get())
        self.original = None
        if self.path and self.path.exists():
            try:
                from PIL import Image
                with Image.open(self.path) as image:
                    self.original = image.convert('RGB')
            except (OSError, ImportError):
                pass
        self.zoom = None
        self.render()

    def resize(self, event):
        if self.resize_job:
            self.after_cancel(self.resize_job)
        self.resize_job = self.after(120, self.render)

    def render(self):
        self.resize_job = None
        self.canvas.delete('all')
        if self.original is None:
            self.canvas.create_text(24, 30, anchor='nw', fill=MUTED,
                                    text='Run the calculation to create this graph.')
            self.canvas.configure(scrollregion=(0, 0, 0, 0))
            return
        from PIL import Image, ImageTk
        width = max(self.canvas.winfo_width()-12, 300)
        scale = self.zoom or min(width/self.original.width, 1)
        size = (max(1, int(self.original.width*scale)), max(1, int(self.original.height*scale)))
        self.photo = ImageTk.PhotoImage(self.original.resize(size, Image.Resampling.LANCZOS))
        self.canvas.create_image(max(0, (width-size[0])//2), 0, anchor='nw', image=self.photo)
        self.canvas.configure(scrollregion=self.canvas.bbox('all'))

    def fit(self):
        self.zoom = None
        self.render()

    def change_zoom(self, factor):
        if self.original:
            current = self.zoom or min(max(self.canvas.winfo_width()-12, 300)/self.original.width, 1)
            self.zoom = max(.15, min(3, current*factor))
            self.render()

    def save(self):
        if self.path and self.path.exists():
            target = filedialog.asksaveasfilename(parent=self, initialfile=self.path.name,
                                                  defaultextension='.png', filetypes=[('PNG image', '*.png')])
            if target:
                try:
                    shutil.copy2(self.path, target)
                except OSError as error:
                    messagebox.showerror('Could not save image', str(error), parent=self)


class TableView(ttk.Frame):
    """Human-readable CSV choices with complete, paged in-app access."""
    def __init__(self, parent):
        super().__init__(parent)
        self.files = {}
        self.page = 0
        self.choice = tk.StringVar()
        self.selector = ttk.Combobox(self, textvariable=self.choice, state='readonly')
        self.selector.pack(fill='x')
        self.selector.bind('<<ComboboxSelected>>', lambda e: self.reset())
        self.explanation = ttk.Label(self, wraplength=900, foreground=MUTED)
        self.explanation.pack(anchor='w', pady=(8, 10))
        frame = ttk.Frame(self)
        frame.pack(fill='both', expand=True)
        frame.rowconfigure(0, weight=1)
        frame.columnconfigure(0, weight=1)
        self.tree = ttk.Treeview(frame, show='headings')
        self.tree.grid(row=0, column=0, sticky='nsew')
        sy = ttk.Scrollbar(frame, command=self.tree.yview)
        sx = ttk.Scrollbar(frame, orient='horizontal', command=self.tree.xview)
        sy.grid(row=0, column=1, sticky='ns')
        sx.grid(row=1, column=0, sticky='ew')
        self.tree.configure(yscrollcommand=sy.set, xscrollcommand=sx.set)
        footer = ttk.Frame(self)
        footer.pack(fill='x', pady=8)
        self.previous = ttk.Button(footer, text='← Previous', command=lambda: self.move(-1))
        self.previous.pack(side='left')
        self.next = ttk.Button(footer, text='Next →', command=lambda: self.move(1))
        self.next.pack(side='left', padx=6)
        self.note = ttk.Label(footer)
        self.note.pack(side='left', padx=8)
        ttk.Button(footer, text='Save CSV copy…', command=self.save).pack(side='right')
        self.filename = ttk.Label(self, foreground=MUTED, wraplength=900)
        self.filename.pack(anchor='w')

    def set_files(self, files):
        self.files = files
        self.selector.configure(values=list(files))
        if self.choice.get() not in files:
            self.choice.set(next(iter(files), ''))
        self.reset()

    def reset(self):
        self.page = 0
        self.show()

    def move(self, delta):
        self.page = max(0, self.page+delta)
        self.show()

    def show(self):
        self.tree.delete(*self.tree.get_children())
        self.previous.configure(state='normal' if self.page else 'disabled')
        self.next.configure(state='disabled')
        entry = self.files.get(self.choice.get())
        if not entry:
            self.tree.configure(columns=())
            self.note.configure(text='Calculate to see saved result tables.')
            self.explanation.configure(text='')
            self.filename.configure(text='')
            return
        path, description = entry
        self.explanation.configure(text=description)
        self.filename.configure(text=f'File: {path.name}')
        try:
            header, records, more = csv_page(path, self.page)
            columns = [str(i) for i in range(len(header))]
            self.tree.configure(columns=columns)
            for key, name in zip(columns, header):
                label = FRIENDLY_COLUMNS.get(name, name.replace('_', ' '))
                self.tree.heading(key, text=label)
                self.tree.column(key, width=max(145, min(360, len(label)*9)), stretch=False)
            for row in records:
                self.tree.insert('', 'end', values=[self.format_value(v) for v in row])
            start = self.page*150+1 if records else 0
            end = self.page*150+len(records)
            self.note.configure(text=f'Rows {start}–{end}' + (' · more available' if more else ' · end of table'))
            self.next.configure(state='normal' if more else 'disabled')
        except (OSError, ValueError) as error:
            self.note.configure(text='Table unavailable. Run the calculation first.')
            self.explanation.configure(text=str(error))

    @staticmethod
    def format_value(value):
        if value == '':
            return '—'
        try:
            number = float(value)
            if any(c in value for c in '.eE'):
                return f'{number:,.6f}'
        except ValueError:
            pass
        return value

    def save(self):
        entry = self.files.get(self.choice.get())
        if entry and entry[0].exists():
            target = filedialog.asksaveasfilename(parent=self, initialfile=entry[0].name,
                                                  defaultextension='.csv', filetypes=[('CSV table', '*.csv')])
            if target:
                try:
                    shutil.copy2(entry[0], target)
                except OSError as error:
                    messagebox.showerror('Could not save table', str(error), parent=self)


class FuelApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title('Fuel Route — from readings to litres')
        self.geometry('1190x850')
        self.minsize(960, 720)
        self.events = queue.Queue()
        self.process = self.server = self.server_log = None
        self.busy = self.stopped = False
        self.actions = []
        self.collected = tk.StringVar(value=str(ROOT/'data/collected'))
        self.case_choice = tk.StringVar(value=CASE_NAMES['opel'])
        self.status = tk.StringVar(value='Ready. Choose Real data to explore the supplied vehicle records.')
        self.result_notice = tk.StringVar(value='Previously saved results. Calculate again to refresh them.')
        self.build()
        self.bind_wrapping(self)
        self.refresh()
        self.protocol('WM_DELETE_WINDOW', self.close)
        self.after(100, self.poll_events)

    def bind_wrapping(self, parent):
        for widget in parent.winfo_children():
            if isinstance(widget, ttk.Label) and int(widget.cget('wraplength') or 0) > 0:
                widget.master.bind('<Configure>', lambda event, label=widget: label.configure(
                    wraplength=max(180, event.width-36)), add='+')
            self.bind_wrapping(widget)

    def label(self, parent, text, heading=False, **kwargs):
        card = str(parent.cget('style')) == 'Card.TFrame'
        default = ('CardHeading.TLabel' if heading else 'CardBody.TLabel') if card else ('Heading.TLabel' if heading else 'TLabel')
        widget = ttk.Label(parent, text=text, style=kwargs.pop('style', default), **kwargs)
        widget.pack(anchor='w', pady=(0, 8))
        return widget

    def button(self, parent, text, command, primary=False):
        widget = ttk.Button(parent, text=text, command=command,
                            style='Primary.TButton' if primary else 'TButton')
        self.actions.append(widget)
        return widget

    def build(self):
        style = ttk.Style(self)
        if 'clam' in style.theme_names():
            style.theme_use('clam')
        style.configure('.', font=('Sans', 11), foreground=INK, background=BG)
        style.configure('TFrame', background=BG)
        style.configure('TLabel', background=BG, foreground=INK)
        style.configure('Heading.TLabel', font=('Sans', 18, 'bold'))
        style.configure('Title.TLabel', font=('Sans', 23, 'bold'))
        style.configure('Small.TLabel', font=('Sans', 10), foreground=MUTED)
        style.configure('Card.TFrame', background=SURFACE, borderwidth=1, relief='solid', bordercolor=LINE)
        style.configure('CardBody.TLabel', background=SURFACE, foreground=MUTED, font=('Sans', 11))
        style.configure('CardHeading.TLabel', background=SURFACE, foreground=INK, font=('Sans', 18, 'bold'))
        style.configure('CardCaption.TLabel', background=SURFACE, foreground=BLUE, font=('Sans', 10, 'bold'))
        style.configure('SimCaption.TLabel', background=SURFACE, foreground='#716095', font=('Sans', 10, 'bold'))
        style.configure('Number.TLabel', background=SURFACE, font=('Sans', 25, 'bold'), foreground=BLUE)
        style.configure('TLabelframe', background=SURFACE, bordercolor=LINE, relief='solid', borderwidth=1)
        style.configure('TLabelframe.Label', background=SURFACE, foreground=MUTED)
        style.configure('TButton', padding=(16, 10), background=SURFACE, foreground=INK,
                        bordercolor=LINE, lightcolor=SURFACE, darkcolor=SURFACE,
                        relief='flat', borderwidth=1, focuscolor=BLUE)
        style.map('TButton', background=[('disabled', '#eef2f6'), ('active', '#eaf2f7')],
                  foreground=[('disabled', '#8a99aa')], bordercolor=[('active', '#a9c4d5')])
        style.configure('Primary.TButton', background=BLUE, foreground=SURFACE,
                        bordercolor=BLUE, lightcolor=BLUE, darkcolor=BLUE, focuscolor='#8ac8db')
        style.map('Primary.TButton', background=[('disabled', '#a8bfca'), ('active', '#10546d')],
                  foreground=[('disabled', '#f4f7fb'), ('active', SURFACE)],
                  bordercolor=[('disabled', '#a8bfca'), ('active', '#10546d')],
                  lightcolor=[('active', '#10546d')], darkcolor=[('active', '#10546d')])
        style.configure('TNotebook', background=BG, borderwidth=0, tabmargins=(0, 0, 0, 8))
        style.configure('TNotebook.Tab', padding=(22, 11), background='#e8eef5', foreground=MUTED,
                        borderwidth=0, bordercolor=BG, lightcolor=BG, darkcolor=BG, focuscolor=BLUE)
        style.map('TNotebook.Tab', background=[('selected', SURFACE), ('active', '#edf3f8')],
                  foreground=[('selected', BLUE), ('active', INK)],
                  lightcolor=[('selected', SURFACE)], darkcolor=[('selected', SURFACE)])
        style.configure('Treeview', rowheight=32, font=('Sans', 10), background=SURFACE,
                        fieldbackground=SURFACE, bordercolor=LINE, borderwidth=1)
        style.map('Treeview', background=[('selected', '#deedf5')], foreground=[('selected', INK)])
        style.configure('Treeview.Heading', font=('Sans', 10, 'bold'), background='#edf2f8',
                        foreground=MUTED, relief='flat', bordercolor=LINE)
        style.configure('TCombobox', padding=8, fieldbackground=SURFACE, background=SURFACE,
                        bordercolor=LINE, arrowcolor=BLUE)
        style.map('TCombobox', fieldbackground=[('readonly', SURFACE)], foreground=[('readonly', INK)])
        style.configure('TEntry', fieldbackground=SURFACE, bordercolor=LINE, padding=8)
        style.configure('TCheckbutton', background=BG)
        style.map('TCheckbutton', background=[('active', BG)])
        style.configure('Horizontal.TProgressbar', background=BLUE, troughcolor='#e1eaf2',
                        bordercolor=BG, lightcolor=BLUE, darkcolor=BLUE)
        self.configure(background=BG)
        header = ttk.Frame(self, padding=(28, 20, 28, 14))
        header.pack(fill='x')
        ttk.Label(header, text='Fuel Route', style='Title.TLabel').pack(anchor='w')
        self.label(header, 'From vehicle readings to fuel used. Explore the data, the calculation and the answer.', foreground=MUTED)
        self.tabs = ttk.Notebook(self)
        self.tabs.pack(fill='both', expand=True, padx=22)
        self.home = ttk.Frame(self.tabs, padding=22)
        self.real = ttk.Frame(self.tabs, padding=18)
        self.sim = ttk.Frame(self.tabs, padding=18)
        self.tools = ttk.Frame(self.tabs, padding=18)
        for frame, text in [(self.home, 'Start'), (self.real, 'Real data'), (self.sim, 'Simulation'), (self.tools, 'Tools')]:
            self.tabs.add(frame, text=text)
        self.build_home()
        self.build_real()
        self.build_simulation()
        self.build_tools()
        footer = ttk.Frame(self, padding=(24, 12))
        footer.pack(fill='x')
        self.stop_button = ttk.Button(footer, text='Stop', command=self.stop, state='disabled')
        self.progress = ttk.Progressbar(footer, mode='indeterminate', length=100)
        ttk.Label(footer, textvariable=self.status, wraplength=820, style='Small.TLabel').pack(side='left')

    def build_home(self):
        content = ttk.Frame(self.home)
        content.pack(fill='both', expand=True)
        self.home.bind('<Configure>', lambda event: content.pack_configure(
            padx=max(0, (event.width-1140)//2)))
        self.label(content, 'CHOOSE WHERE TO START', style='Small.TLabel')
        self.label(content, 'How much fuel did the vehicle use?', heading=True)
        self.label(content, 'Look at the readings  →  Calculate fuel  →  Explore the answer', foreground=MUTED)
        cards = ttk.Frame(content)
        cards.pack(fill='x', pady=(22, 24))
        for i in range(2): cards.columnconfigure(i, weight=1, uniform='home')
        real = ttk.Frame(cards, style='Card.TFrame', padding=24)
        real.grid(row=0, column=0, sticky='nsew', padx=(0, 10))
        self.label(real, 'REAL VEHICLE DATA', style='CardCaption.TLabel')
        self.label(real, 'Explore a recorded journey', heading=True)
        self.label(real, 'See how recorded fuel rates become an estimate of litres used. Compare the Opel result with a matching published refill.', wraplength=430, justify='left')
        self.button(real, 'Explore real data →', lambda: self.tabs.select(self.real), True).pack(anchor='w', pady=(12, 0))
        sim = ttk.Frame(cards, style='Card.TFrame', padding=24)
        sim.grid(row=0, column=1, sticky='nsew', padx=(10, 0))
        self.label(sim, 'SEPARATE SIMULATION', style='SimCaption.TLabel')
        self.label(sim, 'Check a known answer', heading=True)
        self.label(sim, 'Try an artificial delivery route with an exact mathematical answer. Check numerical accuracy separately from the real data.', wraplength=430, justify='left')
        self.button(sim, 'Explore simulation →', lambda: self.tabs.select(self.sim)).pack(anchor='w', pady=(12, 0))
        how = ttk.Frame(content, style='Card.TFrame', padding=22)
        how.pack(fill='x', pady=(0, 16))
        self.label(how, 'The idea is simple', heading=True)
        self.label(how, 'Estimate the fuel used between two readings. Repeat for the journey, then add the amounts.', wraplength=980)
        self.label(how, 'Fuel rate × elapsed time = fuel used. The small areas we add are trapezoids.', wraplength=980)
        self.label(content, 'Ready to use — the supplied data is included. Extra options are under Tools.',
                   wraplength=970, style='Small.TLabel')

    def build_real(self):
        row = ttk.Frame(self.real)
        row.pack(fill='x')
        ttk.Label(row, text='Choose an example:').pack(side='left', padx=(0, 10))
        self.case_select = ttk.Combobox(row, textvariable=self.case_choice, values=list(CASE_NAMES.values()), state='readonly', width=34)
        self.case_select.pack(side='left')
        self.case_select.bind('<<ComboboxSelected>>', lambda e: self.refresh_real())
        self.button(row, 'Calculate real examples', lambda: self.run('real'), True).pack(side='right')
        self.real_title = ttk.Label(self.real, style='Heading.TLabel')
        self.real_title.pack(anchor='w', pady=(16, 6))
        self.real_description = ttk.Label(self.real, wraplength=1030, foreground=MUTED)
        self.real_description.pack(anchor='w', pady=(0, 10))
        self.real_tabs = ttk.Notebook(self.real)
        self.real_tabs.pack(fill='both', expand=True)
        self.answer = ttk.Frame(self.real_tabs, padding=18)
        self.real_graphs = GraphView(self.real_tabs)
        self.real_tables = TableView(self.real_tabs)
        self.method = ttk.Frame(self.real_tabs, padding=18)
        for panel, name in [(self.answer, 'Answer'), (self.real_graphs, 'Graphs'),
                            (self.real_tables, 'Data & tables'), (self.method, 'How it is calculated')]:
            self.real_tabs.add(panel, text=name)
        self.real_values = self.metric_cards(self.answer)
        self.real_finding = ttk.Label(self.answer, wraplength=980, font=('Sans', 13))
        self.real_finding.pack(anchor='w', pady=20)
        self.real_context = ttk.Label(self.answer, wraplength=980, foreground=MUTED)
        self.real_context.pack(anchor='w', pady=(0, 16))
        nav = ttk.Frame(self.answer)
        nav.pack(fill='x', pady=8)
        ttk.Button(nav, text='See the graphs →', command=lambda: self.real_tabs.select(self.real_graphs)).pack(side='left')
        ttk.Button(nav, text='Explore the numbers →', command=lambda: self.real_tabs.select(self.real_tables)).pack(side='left', padx=10)
        ttk.Label(self.answer, textvariable=self.result_notice, wraplength=980, foreground=MUTED).pack(anchor='w', pady=15)
        self.method_text = ttk.Label(self.method, wraplength=970, justify='left', font=('Sans', 12))
        self.method_text.pack(anchor='w', pady=10)
        ttk.Button(self.method, text='Show the shaded trapezoids →', command=self.show_trapezoids).pack(anchor='w', pady=15)

    def metric_cards(self, parent):
        frame = ttk.Frame(parent)
        frame.pack(fill='x', pady=(8, 0))
        values = []
        for i in range(3):
            frame.columnconfigure(i, weight=1, uniform='metrics')
            card = ttk.Frame(frame, padding=18, style='Card.TFrame')
            card.grid(row=0, column=i, sticky='nsew', padx=(0 if i == 0 else 6, 0))
            title = ttk.Label(card, style='CardBody.TLabel')
            title.pack(anchor='w')
            number = ttk.Label(card, text='—', style='Number.TLabel')
            number.pack(anchor='w', pady=10)
            values.append((title, number))
        return values

    def build_simulation(self):
        row = ttk.Frame(self.sim)
        row.pack(fill='x')
        ttk.Label(row, text='A separate, artificial delivery route', style='Heading.TLabel').pack(side='left')
        self.button(row, 'Run simulation', lambda: self.run('simulation'), True).pack(side='right')
        self.label(self.sim, 'Generated readings, not a real vehicle or purchase. The exact answer is known, so we can check numerical accuracy.', wraplength=1030, foreground=MUTED)
        self.sim_tabs = ttk.Notebook(self.sim)
        self.sim_tabs.pack(fill='both', expand=True, pady=(10, 0))
        answer = ttk.Frame(self.sim_tabs, padding=18)
        self.sim_graphs = GraphView(self.sim_tabs)
        self.sim_tables = TableView(self.sim_tabs)
        for frame, name in [(answer, 'Answer'), (self.sim_graphs, 'Graphs'), (self.sim_tables, 'Data & tables')]:
            self.sim_tabs.add(frame, text=name)
        self.sim_answer = answer
        self.sim_values = self.metric_cards(answer)
        self.label(answer, 'Four driving legs with idling stops make a 20-minute cycle. We generate readings every 5 seconds, then use the same trapezoidal calculation as for real data.', wraplength=970)
        self.label(answer, 'The exact total comes from integrating the declared mathematical formulas. It is independent of the sampled trapezoid estimate.', wraplength=970, foreground=MUTED)
        self.label(answer, 'Shorter sample intervals reduce the numerical error in this controlled model. Simulation values never feed into either real-data result.', wraplength=970, foreground=MUTED)
        ttk.Button(answer, text='See the simulated route and error graph →', command=lambda: self.sim_tabs.select(self.sim_graphs)).pack(anchor='w', pady=20)

    def build_tools(self):
        tabs = ttk.Notebook(self.tools)
        tabs.pack(fill='both', expand=True)
        checks = ttk.Frame(tabs, padding=18)
        data = ttk.Frame(tabs, padding=18)
        notebooks = ttk.Frame(tabs, padding=18)
        activity = ttk.Frame(tabs, padding=12)
        sources = TableView(tabs)
        for panel, name in [(checks, 'Check the project'), (data, 'Manage data'), (notebooks, 'Notebook'), (activity, 'Activity log')]:
            tabs.add(panel, text=name)
        tabs.add(sources, text='Source records')
        sources.set_files({
            'Published refill history': (ROOT/'data/external/opel_corsa/refueling_history.csv',
                                         'Original published refill records. Refueling is the pump-volume field; Trapez_l is already a calculated estimate.'),
            'How we selected the matching period': (ROOT/'data/external/opel_corsa/interval_audit.csv',
                                                    'Source intervals checked during conversion, including eligibility and exclusion reasons.'),
        })
        self.source_tables = sources
        self.tool_tabs, self.activity_tab = tabs, activity
        self.label(checks, 'Check that everything still works', heading=True)
        self.label(checks, 'Run the software checks, or run the complete demonstration. Results, graphs and tables stay available inside the app.', wraplength=970)
        self.button(checks, 'Run software checks', lambda: self.run('tests'), True).pack(anchor='w', pady=10)
        self.include_notebook = tk.BooleanVar(value=False)
        self.notebook_toggle = ttk.Checkbutton(checks, text='Also execute the Jupyter notebook (takes longer)', variable=self.include_notebook)
        self.notebook_toggle.pack(anchor='w', pady=12)
        self.button(checks, 'Run complete demonstration', lambda: self.run('all')).pack(anchor='w')
        self.label(checks, 'This checks the code, calculates both real examples, generates graphs and runs the separate simulation.', wraplength=970, foreground=MUTED)
        self.label(data, 'Your supplied data is ready', heading=True)
        self.label(data, 'Normal calculations need no download. Use these options only to get the original public files again or rebuild the converted inputs.', wraplength=970)
        row = ttk.Frame(data)
        row.pack(fill='x', pady=10)
        for text, command in [('Download original source', lambda: self.run('download')),
                              ('Use a downloaded ZIP…', self.choose_archive),
                              ('Rebuild public inputs', lambda: self.run('import'))]:
            self.button(row, text, command).pack(side='left', padx=(0, 8))
        self.label(data, 'Downloads can be large. After downloading or choosing a ZIP, use Rebuild public inputs to convert the original files.', wraplength=970, foreground=MUTED)
        self.label(data, 'Use another matching readings/refill folder', heading=True)
        self.label(data, 'The folder must contain trip_log.csv and refuel.csv for the same period. This affects the real refill comparison; VED and simulation stay separate.', wraplength=970)
        row = ttk.Frame(data)
        row.pack(fill='x', pady=10)
        self.folder_entry = ttk.Entry(row, textvariable=self.collected)
        self.folder_entry.pack(side='left', fill='x', expand=True)
        self.folder_entry.configure(state='readonly')
        self.button(row, 'Choose folder…', self.choose_folder).pack(side='left', padx=8)
        self.button(data, 'Use the included public data', self.default_folder).pack(anchor='w')
        self.label(notebooks, 'Detailed calculations in Jupyter', heading=True)
        self.label(notebooks, 'The app already shows answers, graphs and tables. Open the notebook when you want the longer calculation walkthrough.', wraplength=970)
        self.button(notebooks, 'Open notebook in browser', self.open_jupyter, True).pack(anchor='w', pady=10)
        self.button(notebooks, 'Execute and save a notebook copy', lambda: self.run('notebook')).pack(anchor='w', pady=10)
        self.label(notebooks, 'The notebook documents the bundled public datasets. A successful execution saves a separate copy under outputs/notebooks; the original is preserved.', wraplength=970, foreground=MUTED)
        self.log = ScrolledText(activity, wrap='word', font=('Monospace', 10), state='disabled')
        self.log.pack(fill='both', expand=True)

    def selected_case(self):
        return next((key for key, value in CASE_NAMES.items() if value == self.case_choice.get()), 'opel')

    def fill_cards(self, cards, entries):
        for (title, number), (label, value) in zip(cards, entries):
            title.configure(text=label)
            number.configure(text=value)

    def refresh(self):
        self.refresh_real()
        self.source_tables.show()
        try:
            values = read_summary(ROOT/'outputs/results/simulated_fuel_validation.csv')
            numbers = [values.get(key) for key in ['Simulated trapezoidal fuel estimate (5 s samples)',
                       'Simulated analytical fuel reference', 'Simulated fuel relative numerical error']]
            self.fill_cards(self.sim_values, [(label, f'{value[0]:.6f} {value[1]}' if value else '—')
                                             for label, value in zip(['Estimated fuel', 'Exact model answer', 'Numerical error'], numbers)])
        except (OSError, ValueError, KeyError) as error:
            self.append_log(f'Cannot load simulation results: {error}\n')
        self.sim_graphs.set_paths({'Simulated route and numerical error': ROOT/'outputs/graphs/simulated_delivery_route.png'})
        self.sim_tables.set_files(table_choices('simulation', self.collected.get()))

    def refresh_real(self):
        case = self.selected_case()
        custom = Path(self.collected.get()).resolve() != ROOT/'data/collected'
        comparison_label = 'Your refill comparison' if custom else CASE_NAMES['opel']
        self.case_select.configure(values=[comparison_label, CASE_NAMES['ved']])
        if case == 'opel':
            self.case_choice.set(comparison_label)
        self.real_title.configure(text='Your matching readings and refill' if case == 'opel' and custom else CASE_TEXT[case][0])
        self.real_description.configure(text=('We use the matching CSVs in your selected folder. Calculate to see the estimate, refill comparison and graphs.' if custom and case == 'opel' else CASE_TEXT[case][1]))
        current = case == 'ved' or comparison_is_current(self.collected.get())
        file = 'fuel_consumption_results.csv' if case == 'ved' else 'fuel_actual_comparison.csv'
        try:
            values = read_summary(ROOT/'outputs/results'/file) if current else {}
        except (OSError, ValueError, KeyError) as error:
            values = {}
            self.append_log(f'Cannot load saved results: {error}\n')
        if case == 'ved':
            keys = ['Primary estimate (all readings)', 'Distance from speed integral', 'Consumption per 100 km']
            labels = ['Estimated fuel', 'Distance travelled', 'Consumption per 100 km']
            finding = 'We added the fuel amounts from 470 intervals across 471 recorded readings.'
            context = 'This is a real 5.2-minute trip. There is no matching purchase record, so we do not claim a receipt-based error.'
            method = ('1. Read the recorded time and fuel rate.\n\n2. Take two neighbouring rates and find their average.\n\n3. Multiply by the time between them, in hours.\n\n4. Repeat and add all the small fuel amounts.\n\nActual first interval: 7.8 L/h for 0.5 seconds.\nFuel = (7.8 + 7.8) ÷ 2 × (0.5 ÷ 3600) = 0.001083 L.\n\nAdding all 470 trapezoids gives about 0.565476 L.')
            graphs = {'Trip speed and fuel rate': ROOT/'outputs/graphs/drive_cycle_speed_fuel_rate.png',
                      'First five trapezoids · actual readings': ROOT/'outputs/graphs/ved_trapezoids.png'}
        else:
            refill_key = next((key for key in values if key in ['Published pump-refill volume', 'Actual fuel purchased (full-to-full refill)']), 'Published pump-refill volume')
            keys = ['Estimated fuel (all route readings)', refill_key, 'Relative difference']
            labels = ['Estimated fuel', 'Matching refill', 'Difference from refill']
            if all(key in values for key in keys):
                gap = values[keys[0]][0]-values[keys[1]][0]
                finding = f'The estimate is {abs(gap):.3f} litres {"below" if gap < 0 else "above" if gap > 0 else "equal to"} the matching refill.'
            else:
                finding = 'Choose Calculate real examples to calculate fuel from the supplied readings.'
            context = ('The public example contains 34,038 readings in 24 sessions. Pump litres are owner-reported. Missing coverage, model uncertainty and refill variation can affect the difference.' if not custom else 'Check that readings and refill cover the same period. A small difference alone does not prove complete logging coverage.')
            method = ('1. Read the fuel rates and timestamps.\n\n2. Estimate fuel between neighbouring readings using trapezoids.\n\n3. Add the amounts within each logging session.\n\n4. Compare the total with the separately supplied refill.\n\nFor the included public example:\nFirst rates: 0.516 and 0.552 L/h, separated by 1.200542 seconds.\nFirst fuel amount ≈ 0.00017808 L.\n\nAll session totals ≈ 35.510696 L, compared with 36.22 L at the pump.\nWe exclude gaps between sessions; we do not invent readings for them.')
            if custom:
                method = ('For your CSVs we average neighbouring fuel rates, multiply by elapsed hours and add within each session.\n\nWe compare that total with your matching refill record. See Data & tables for the actual inputs and calculated totals.\n\nThe graph of shaded trapezoids uses your first recorded session.')
            graphs = {'Recorded journey and refill comparison': ROOT/'outputs/graphs/own_route_speed_fuel_rate.png',
                      'First five trapezoids · actual readings': ROOT/'outputs/graphs/opel_trapezoids.png'} if current else {}
        entries = [(label, f'{values[key][0]:.3f} {values[key][1]}' if key in values else '—') for label, key in zip(labels, keys)]
        if case == 'ved' and keys[0] in values:
            entries[0] = (labels[0], f'{values[keys[0]][0]:.6f} L')
        self.fill_cards(self.real_values, entries)
        self.real_finding.configure(text=finding)
        self.real_context.configure(text=context)
        self.method_text.configure(text=method)
        self.real_graphs.set_paths(graphs)
        files = table_choices(case, self.collected.get())
        if not current:
            files = {label: entry for label, entry in files.items() if '(input)' in label}
        self.real_tables.set_files(files)

    def show_trapezoids(self):
        choices = list(self.real_graphs.paths)
        if len(choices) > 1:
            self.real_graphs.choice.set(choices[1])
            self.real_graphs.load()
        self.real_tabs.select(self.real_graphs)

    def set_busy(self, busy):
        self.busy = busy
        for button in self.actions:
            button.configure(state='disabled' if busy else 'normal')
        self.notebook_toggle.configure(state='disabled' if busy else 'normal')
        self.stop_button.configure(state='normal' if busy else 'disabled')
        if busy:
            self.stop_button.pack(side='right')
            self.progress.pack(side='right', padx=12)
            self.progress.start(12)
        else:
            self.progress.stop()
            self.progress.pack_forget()
            self.stop_button.pack_forget()

    def append_log(self, text):
        self.log.configure(state='normal')
        self.log.insert('end', text)
        self.log.see('end')
        self.log.configure(state='disabled')

    def run(self, action, archive=None):
        if self.busy: return
        if (action == 'all' and self.include_notebook.get()
                and Path(self.collected.get()).resolve() != ROOT/'data/collected'):
            messagebox.showinfo('Notebook uses the public example', 'Uncheck notebook execution when using your own CSV folder.', parent=self)
            return
        args = [sys.executable, '-u', str(ROOT/'gui/workflow.py'), action, '--collected-dir', self.collected.get()]
        if action == 'all' and not self.include_notebook.get(): args.append('--skip-notebook')
        if archive: args.extend(['--archive', str(archive)])
        self.set_busy(True)
        self.stopped = False
        names = {'real': 'Calculating the real examples', 'simulation': 'Running the separate simulation',
                 'tests': 'Checking the project', 'all': 'Running the complete demonstration',
                 'notebook': 'Executing the notebook', 'download': 'Downloading the public source',
                 'archive': 'Inspecting the source ZIP', 'import': 'Rebuilding public input files'}
        self.status.set(names.get(action, action)+'… You can explore the tabs while this runs.')
        self.append_log(f'\n{names.get(action, action)}\n')
        if action in {'real', 'all'}:
            self.result_notice.set('Calculation in progress. Any displayed results are from the previous completed run.')
        try:
            self.process = subprocess.Popen(args, cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                            text=True, bufsize=1, **child_options())
        except OSError as error:
            self.set_busy(False)
            self.status.set('Could not start. See Tools → Activity log.')
            self.append_log(f'{error}\n')
            return
        process = self.process
        def collect():
            try:
                for line in process.stdout: self.events.put(('log', line))
                self.events.put(('done', (action, process.wait())))
            except (OSError, UnicodeError) as error:
                self.events.put(('log', f'{error}\n'))
                stop_process(process)
                self.events.put(('done', (action, 1)))
            finally:
                process.stdout.close()
        threading.Thread(target=collect, daemon=True).start()

    def poll_events(self):
        for _ in range(200):
            try: kind, payload = self.events.get_nowait()
            except queue.Empty: break
            if kind == 'log': self.append_log(payload)
            else:
                action, code = payload
                self.process = None
                self.set_busy(False)
                if self.stopped:
                    text = 'Stopped. Some outputs may be incomplete; run again to refresh them.'
                elif code:
                    text = 'This step could not finish. Details are in Tools → Activity log.'
                else:
                    text = {
                        'real': 'Done. Real-data answers, graphs and tables are ready.',
                        'simulation': 'Done. The separate simulation results are ready.',
                        'tests': 'Software checks passed. Your data and answers were not recalculated.',
                        'all': 'Complete demonstration passed. Real and simulated results are ready.',
                        'download': 'Source downloaded. Use Rebuild public inputs to convert it.',
                        'archive': 'Source ZIP inspected. Use Rebuild public inputs to convert it.',
                        'import': 'Public inputs rebuilt. Calculate real examples to refresh the graphs.',
                        'notebook': 'Notebook completed. An executed copy was saved under outputs/notebooks.',
                    }.get(action, 'Done.')
                self.status.set(text)
                if action in {'real', 'all'}:
                    self.result_notice.set(text if code or self.stopped else 'Real-data results refreshed. Source details and full precision are available in Data & tables.')
                self.append_log('\n'+text+'\n')
                self.refresh()
                if code == 0 and not self.stopped:
                    if action in {'real', 'all'}:
                        self.tabs.select(self.real)
                        self.real_tabs.select(self.answer)
                    elif action == 'simulation':
                        self.tabs.select(self.sim)
                        self.sim_tabs.select(self.sim_answer)
        self.after(100, self.poll_events)

    def stop(self):
        if not self.busy:
            return
        self.stopped = True
        self.status.set('Stopping the current job…')
        stop_process(self.process)

    def choose_folder(self):
        folder = filedialog.askdirectory(initialdir=self.collected.get(), title='Choose matching readings and refill CSV folder')
        if folder:
            missing = [name for name in ['trip_log.csv', 'refuel.csv'] if not (Path(folder)/name).is_file()]
            if missing:
                messagebox.showerror('Missing input files', 'This folder needs: '+', '.join(missing), parent=self)
                return
            self.collected.set(folder)
            self.result_notice.set('Input folder changed. Calculate to get matching results.')
            self.refresh_real()

    def default_folder(self):
        self.collected.set(str(ROOT/'data/collected'))
        self.result_notice.set('Included public inputs selected. Calculate to refresh the results.')
        self.refresh_real()

    def choose_archive(self):
        path = filedialog.askopenfilename(title='Choose downloaded source ZIP', filetypes=[('ZIP archive', '*.zip')])
        if path: self.run('archive', path)

    def open_jupyter(self):
        if self.server and self.server.poll() is None:
            messagebox.showinfo('Jupyter is running', 'The notebook server is already running. Its address is in outputs/jupyter.log.', parent=self)
            return
        try:
            path = ROOT/'outputs/jupyter.log'
            path.parent.mkdir(parents=True, exist_ok=True)
            if self.server_log: self.server_log.close()
            self.server_log = path.open('w')
            self.server = subprocess.Popen([sys.executable, '-m', 'notebook', str(ROOT/'notebooks/Fuel_Consumption_Analysis.ipynb')],
                                            cwd=ROOT, stdout=self.server_log, stderr=subprocess.STDOUT, **child_options())
            self.status.set('Opening Jupyter in your browser…')
            self.after(3000, self.check_server)
        except OSError as error:
            messagebox.showerror('Could not open Jupyter', str(error), parent=self)

    def check_server(self):
        if self.server and self.server.poll() is not None:
            self.status.set('Jupyter could not stay open. See Tools → Activity log.')
            self.append_log((ROOT/'outputs/jupyter.log').read_text(errors='replace'))

    def close(self):
        stop_process(self.process)
        stop_process(self.server)
        if self.server_log: self.server_log.close()
        self.destroy()


if __name__ == '__main__':
    try:
        FuelApp().mainloop()
    except tk.TclError as error:
        raise SystemExit(f'Cannot open the desktop window: {error}\nRun this GUI from your graphical desktop terminal.')
