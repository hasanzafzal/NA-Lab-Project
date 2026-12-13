"""Launch with: .venv/bin/python gui/app.py"""
import csv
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

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from gui.workflow import preview_csv

GRAPH_FILES = {
    'VED trip: speed and fuel rate': 'drive_cycle_speed_fuel_rate.png',
    'Opel: logged readings and refill comparison': 'own_route_speed_fuel_rate.png',
    'Simulation: route and numerical error': 'simulated_delivery_route.png',
}


def child_options():
    env = os.environ.copy()
    env['PATH'] = str(Path(sys.executable).parent) + os.pathsep + env.get('PATH', '')
    return {'env': env, **({'start_new_session': True} if os.name != 'nt' else {})}


def stop_process(process):
    if process is None or process.poll() is not None:
        return
    if os.name != 'nt':
        try:
            os.killpg(process.pid, signal.SIGTERM)
        except ProcessLookupError:
            pass
    else:
        process.terminate()


class FuelApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title('Fuel Route • Numerical Analysis')
        self.geometry('1220x820')
        self.minsize(950, 650)
        self.events = queue.Queue()
        self.process = None
        self.server = None
        self.server_log = None
        self.busy = False
        self.action_buttons = []
        self.collected = tk.StringVar(value=str(ROOT/'data/collected'))
        self.include_notebook = tk.BooleanVar(value=True)
        self.status = tk.StringVar(value='Ready — existing saved results are shown below.')
        self.graph_choice = tk.StringVar(value=next(iter(GRAPH_FILES)))
        self.csv_choice = tk.StringVar()
        self.image_ref = None
        self._build()
        self.refresh()
        self.protocol('WM_DELETE_WINDOW', self.close)
        self.after(100, self.poll_events)

    def _build(self):
        style = ttk.Style(self)
        if 'clam' in style.theme_names():
            style.theme_use('clam')
        style.configure('Title.TLabel', font=('Sans', 21, 'bold'))
        style.configure('Sub.TLabel', font=('Sans', 10))
        style.configure('TButton', padding=(10, 7))
        header = ttk.Frame(self, padding=(22, 16))
        header.pack(fill='x')
        ttk.Label(header, text='Fuel used on a route', style='Title.TLabel').pack(anchor='w')
        ttk.Label(header, text='Composite trapezoidal integration • real measurements, published refill comparison and simulated validation',
                  style='Sub.TLabel').pack(anchor='w', pady=(4, 0))
        body = ttk.Frame(self, padding=(16, 0, 16, 10))
        body.pack(fill='both', expand=True)
        controls = ttk.Frame(body, padding=(0, 0, 16, 0))
        controls.pack(side='left', fill='y')
        self.add_button(controls, '▶  Run full workflow', lambda: self.run('all'))
        self.notebook_toggle = ttk.Checkbutton(controls, text='Include notebook execution', variable=self.include_notebook)
        self.notebook_toggle.pack(anchor='w', pady=(0, 12))
        for label, action in [('Run analysis', 'analysis'), ('Generate all graphs', 'plots'),
                              ('Run tests', 'tests'), ('Execute notebook', 'notebook')]:
            self.add_button(controls, label, lambda task=action: self.run(task))
        ttk.Separator(controls).pack(fill='x', pady=12)
        self.add_button(controls, 'Open Jupyter notebook', self.open_jupyter)
        self.add_button(controls, 'Open output folder', lambda: self.open_path(ROOT/'outputs'))
        ttk.Separator(controls).pack(fill='x', pady=12)
        ttk.Label(controls, text='Optional source preparation').pack(anchor='w')
        self.add_button(controls, 'Download public source', lambda: self.run('download'))
        self.add_button(controls, 'Inspect downloaded ZIP…', self.choose_archive)
        self.add_button(controls, 'Rebuild public CSVs', lambda: self.run('import'))
        ttk.Label(controls, text='Normal runs use included CSVs.\nNo source download is needed.', wraplength=210).pack(anchor='w', pady=8)
        self.stop_button = ttk.Button(controls, text='Stop current job', command=self.stop, state='disabled')
        self.stop_button.pack(fill='x', pady=(10, 3))
        self.tabs = ttk.Notebook(body)
        self.tabs.pack(side='left', fill='both', expand=True)
        self.summary_tab = ttk.Frame(self.tabs, padding=16)
        self.plot_tab = ttk.Frame(self.tabs, padding=10)
        self.csv_tab = ttk.Frame(self.tabs, padding=10)
        self.log_tab = ttk.Frame(self.tabs, padding=10)
        for frame, label in [(self.summary_tab,'Results'),(self.plot_tab,'Graphs'),(self.csv_tab,'CSV tables'),(self.log_tab,'Activity log')]:
            self.tabs.add(frame, text=label)
        ttk.Label(self.summary_tab, text='What are we calculating?', font=('Sans', 14, 'bold')).pack(anchor='w')
        ttk.Label(self.summary_tab, text='Fuel rate (L/h) tells us how quickly fuel is being used. We add the trapezoid areas between neighbouring readings to estimate litres used. Speed integrated over time gives distance.',
                  wraplength=740, justify='left').pack(fill='x', pady=(8, 14))
        summary_frame = ttk.Frame(self.summary_tab)
        summary_frame.pack(fill='x')
        self.summary = ttk.Treeview(summary_frame, columns=('case','result'), show='headings', height=10)
        self.summary.heading('case', text='Case / quantity')
        self.summary.heading('result', text='Latest saved result')
        self.summary.column('case', width=290)
        self.summary.column('result', width=330)
        summary_scroll = ttk.Scrollbar(summary_frame, orient='vertical', command=self.summary.yview)
        summary_scroll.pack(side='right', fill='y')
        self.summary.pack(side='left', fill='both', expand=True)
        self.summary.configure(yscrollcommand=summary_scroll.set)
        ttk.Label(self.summary_tab, text='VED: a real recorded trip, with no matching purchase receipt.\nPublic Opel: model-derived rates compared with owner-reported pump litres; complete logging coverage is unverified.\nSimulation: a declared mathematical model with an exact integral; it checks numerical accuracy.',
                  wraplength=740, justify='left').pack(fill='x', pady=14)
        ttk.Label(self.summary_tab, text='Run full workflow: tests → analysis → graphs → notebook (if checked).\nThe notebook uses the bundled public comparison. A custom CSV folder affects analysis and graphs only.',
                  wraplength=740, justify='left').pack(fill='x', pady=8)
        ttk.Label(self.summary_tab, text='Comparison CSV folder (contains trip_log.csv and refuel.csv):').pack(anchor='w', pady=(12, 3))
        folder_row = ttk.Frame(self.summary_tab)
        folder_row.pack(fill='x')
        self.folder_entry = ttk.Entry(folder_row, textvariable=self.collected)
        self.folder_entry.pack(side='left', fill='x', expand=True)
        self.add_button(folder_row, 'Choose…', self.choose_folder, side='left')
        ttk.Label(self.summary_tab, text='Tables show saved files; the activity log records whether the latest job passed.', wraplength=740).pack(anchor='w', pady=10)
        self.graph_select = ttk.Combobox(self.plot_tab, values=list(GRAPH_FILES), textvariable=self.graph_choice, state='readonly')
        self.graph_select.pack(fill='x', pady=(0, 8))
        self.graph_select.bind('<<ComboboxSelected>>', lambda e: self.show_graph())
        canvas_frame = ttk.Frame(self.plot_tab)
        canvas_frame.pack(fill='both', expand=True)
        self.canvas = tk.Canvas(canvas_frame, background='white', highlightthickness=0)
        scroll = ttk.Scrollbar(canvas_frame, orient='vertical', command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=scroll.set)
        scroll.pack(side='right', fill='y')
        self.canvas.pack(side='left', fill='both', expand=True)
        self.canvas.bind('<Configure>', lambda e: self.show_graph())
        ttk.Button(self.plot_tab, text='Open graph at full size', command=self.open_graph).pack(anchor='e', pady=5)
        self.csv_select = ttk.Combobox(self.csv_tab, textvariable=self.csv_choice, state='readonly')
        self.csv_select.pack(fill='x', pady=(0, 8))
        self.csv_select.bind('<<ComboboxSelected>>', lambda e: self.show_csv())
        table_frame = ttk.Frame(self.csv_tab)
        table_frame.pack(fill='both', expand=True)
        self.table = ttk.Treeview(table_frame, show='headings')
        sy = ttk.Scrollbar(table_frame, command=self.table.yview)
        sx = ttk.Scrollbar(table_frame, orient='horizontal', command=self.table.xview)
        self.table.configure(yscrollcommand=sy.set, xscrollcommand=sx.set)
        sy.pack(side='right', fill='y');sx.pack(side='bottom', fill='x')
        self.table.pack(fill='both', expand=True)
        self.csv_note = ttk.Label(self.csv_tab)
        self.csv_note.pack(anchor='w', pady=6)
        ttk.Button(self.csv_tab, text='Open selected CSV', command=self.open_csv).pack(anchor='e')
        self.log = ScrolledText(self.log_tab, wrap='word', font=('Monospace', 10), state='disabled')
        self.log.pack(fill='both', expand=True)
        footer = ttk.Frame(self, padding=(18, 0, 18, 12))
        footer.pack(fill='x')
        self.progress = ttk.Progressbar(footer, mode='indeterminate', length=120)
        self.progress.pack(side='right')
        ttk.Label(footer, textvariable=self.status, wraplength=850).pack(side='left')

    def add_button(self, parent, label, command, side=None):
        button = ttk.Button(parent, text=label, command=command)
        button.pack(fill='x', pady=3, **({'side': side} if side else {}))
        self.action_buttons.append(button)
        return button

    def append_log(self, text):
        self.log.configure(state='normal')
        self.log.insert('end', text)
        self.log.see('end')
        self.log.configure(state='disabled')

    def set_busy(self, busy):
        self.busy = busy
        for button in self.action_buttons:
            button.configure(state='disabled' if busy else 'normal')
        self.folder_entry.configure(state='disabled' if busy else 'normal')
        self.notebook_toggle.configure(state='disabled' if busy else 'normal')
        self.stop_button.configure(state='normal' if busy else 'disabled')
        if busy:self.progress.start(12)
        else:self.progress.stop()

    def run(self, action, archive=None):
        if self.busy:return
        if (action == 'all' and self.include_notebook.get()
                and Path(self.collected.get()).resolve() != ROOT/'data/collected'):
            messagebox.showinfo('Custom CSV comparison',
                                'Uncheck Include notebook execution for a custom CSV folder. '
                                'The existing notebook documents the bundled public dataset.', parent=self)
            return
        args = [sys.executable, '-u', str(ROOT/'gui/workflow.py'), action,
                '--collected-dir', self.collected.get()]
        if action == 'all' and not self.include_notebook.get():args.append('--skip-notebook')
        if archive:args.extend(['--archive', str(archive)])
        self.set_busy(True)
        self.stopped = False
        self.status.set(f'Running {action}…')
        self.append_log(f'\nRunning {action} with {sys.executable}\n')
        self.tabs.select(self.log_tab)
        try:
            self.process = subprocess.Popen(args, cwd=ROOT, stdout=subprocess.PIPE,
                                            stderr=subprocess.STDOUT, text=True, bufsize=1,
                                            **child_options())
        except OSError as error:
            self.set_busy(False);self.status.set('Could not start job.')
            self.append_log(f'{error}\n');return
        process = self.process
        def collect():
            try:
                for line in process.stdout:self.events.put(('log', line))
                code=process.wait()
                self.events.put(('done', (action,code)))
            except (OSError, UnicodeError) as error:
                self.events.put(('log', f'Cannot read job output: {error}\n'))
                stop_process(process)
                self.events.put(('done', (action, 1)))
            finally:
                process.stdout.close()
        threading.Thread(target=collect, daemon=True).start()

    def poll_events(self):
        for _ in range(200):
            try:kind, payload = self.events.get_nowait()
            except queue.Empty:break
            if kind=='log':self.append_log(payload)
            elif kind=='done':
                action,code=payload
                self.process=None
                self.set_busy(False)
                text = ('Stopped; a job may have produced partial outputs.' if self.stopped else
                        f'{action}: completed successfully.' if code==0 else f'{action}: failed — see activity log.')
                self.status.set(text)
                self.append_log('\n'+text+'\n')
                self.refresh()
                if code==0 and not self.stopped:self.tabs.select(self.summary_tab)
        self.after(100,self.poll_events)

    def stop(self):
        self.stopped=True
        stop_process(self.process)
        self.status.set('Stopping current job…')

    def choose_folder(self):
        folder=filedialog.askdirectory(initialdir=self.collected.get(),title='Choose matching route/refill CSV folder')
        if folder:self.collected.set(folder)

    def choose_archive(self):
        path=filedialog.askopenfilename(title='Choose downloaded source ZIP',filetypes=[('ZIP archive','*.zip')])
        if path:self.run('archive',path)

    def refresh(self):
        self.summary.delete(*self.summary.get_children())
        specs=[('VED','fuel_consumption_results.csv'),('Refill comparison','fuel_actual_comparison.csv'),
               ('Simulation','simulated_fuel_validation.csv')]
        for label, filename in specs:
            path=ROOT/'outputs/results'/filename
            if not path.exists():
                self.summary.insert('', 'end', values=(label,'No saved result — run analysis'))
                continue
            try:
                with path.open(newline='') as stream:
                    for row in csv.DictReader(stream):
                        if ('fuel' in row['quantity'].lower() or 'difference' in row['quantity'].lower()
                            or row['quantity']=='Primary estimate (all readings)'):
                            self.summary.insert('', 'end', values=(f"{label}: {row['quantity']}",f"{float(row['value']):.6f} {row['unit']}"))
            except (OSError,ValueError,KeyError) as error:self.append_log(f'Cannot read {filename}: {error}\n')
        files=sorted((ROOT/'outputs/results').glob('*.csv'))
        audit=ROOT/'data/external/opel_corsa/interval_audit.csv'
        if audit.exists():files.append(audit)
        self.csv_files={str(path.relative_to(ROOT)):path for path in files}
        self.csv_select.configure(values=list(self.csv_files))
        if self.csv_choice.get() not in self.csv_files:
            self.csv_choice.set(next(iter(self.csv_files),''))
        self.show_csv();self.show_graph()

    def show_csv(self):
        self.table.delete(*self.table.get_children())
        path=getattr(self,'csv_files',{}).get(self.csv_choice.get())
        if not path:return
        try:
            header,records,truncated=preview_csv(path)
            keys=[str(i) for i in range(len(header))]
            self.table.configure(columns=keys)
            for key,name in zip(keys,header):
                self.table.heading(key,text=name)
                self.table.column(key,width=max(130,min(340,len(name)*9)),stretch=False)
            for row in records:self.table.insert('','end',values=row)
            self.csv_note.configure(text=f"{'First' if truncated else 'All'} {len(records)} rows shown. Open the CSV to inspect the complete table.")
        except (OSError,csv.Error) as error:self.csv_note.configure(text=str(error))

    def show_graph(self):
        self.canvas.delete('all')
        path=ROOT/'outputs/graphs'/GRAPH_FILES[self.graph_choice.get()]
        if not path.exists():
            self.canvas.create_text(20,30,anchor='nw',text='No saved graph. Choose Generate all graphs.')
            return
        try:
            picture=tk.PhotoImage(file=str(path))
            width=max(self.canvas.winfo_width()-12,400)
            factor=max(1,(picture.width()+width-1)//width)
            self.image_ref=picture.subsample(factor,factor)
            self.canvas.create_image(0,0,anchor='nw',image=self.image_ref)
            self.canvas.configure(scrollregion=(0,0,self.image_ref.width(),self.image_ref.height()))
        except tk.TclError as error:self.canvas.create_text(20,30,anchor='nw',text=str(error))

    def open_graph(self):self.open_path(ROOT/'outputs/graphs'/GRAPH_FILES[self.graph_choice.get()])
    def open_csv(self):
        path=self.csv_files.get(self.csv_choice.get())
        if path:self.open_path(path)

    def open_path(self,path):
        try:
            if sys.platform=='win32':os.startfile(path)
            else:subprocess.Popen(['open' if sys.platform=='darwin' else 'xdg-open',str(path)],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        except OSError as error:messagebox.showerror('Could not open file',str(error),parent=self)

    def open_jupyter(self):
        if self.server and self.server.poll() is None:
            messagebox.showinfo('Jupyter is running','Jupyter is already running. Its local address is in outputs/jupyter.log.',parent=self)
            return
        try:
            path=ROOT/'outputs/jupyter.log';path.parent.mkdir(parents=True,exist_ok=True)
            self.server_log=path.open('w')
            self.server=subprocess.Popen([sys.executable,'-m','notebook',str(ROOT/'notebooks/Fuel_Consumption_Analysis.ipynb')],cwd=ROOT,stdout=self.server_log,stderr=subprocess.STDOUT,**child_options())
            self.status.set('Starting Jupyter in your browser; server details are in outputs/jupyter.log.')
            self.after(3000,self.check_server)
        except OSError as error:messagebox.showerror('Jupyter could not start',str(error),parent=self)

    def check_server(self):
        if self.server and self.server.poll() is not None:
            self.status.set('Jupyter stopped; see outputs/jupyter.log.')
            self.append_log((ROOT/'outputs/jupyter.log').read_text(errors='replace'))
            self.tabs.select(self.log_tab)

    def close(self):
        stop_process(self.process)
        stop_process(self.server)
        if self.server_log:self.server_log.close()
        self.destroy()


if __name__=='__main__':
    try:
        FuelApp().mainloop()
    except tk.TclError as error:
        raise SystemExit(f'Cannot open the desktop window: {error}\nRun this GUI from your graphical desktop terminal.')
