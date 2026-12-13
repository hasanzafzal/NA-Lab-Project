"""GUI jobs, also executable without a desktop for verification."""
import argparse
import csv
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def preview_csv(path, limit=300):
    """Read a bounded preview; do not load large result tables into the GUI."""
    with Path(path).open(newline='', encoding='utf-8-sig') as stream:
        reader = csv.reader(stream)
        header = next(reader, [])
        records = []
        for row in reader:
            if len(records) == limit:
                return header, records, True
            records.append(row)
    return header, records, False


def run_script(script, *args):
    subprocess.run([sys.executable, '-u', str(ROOT / script), *map(str, args)],
                   cwd=ROOT, check=True)


def make_plots(collected):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from fuel_analysis import analyse_ved, load_route_comparison
    from simulated_route import analyse_simulation
    from plot_actual_comparison import plot_route_comparison
    from plot_simulation import plot_simulation

    analyse_ved(ROOT)
    _, rows, _ = preview_csv(ROOT/'outputs/results/fuel_consumption_data_table.csv', limit=1000)
    fig, axes = plt.subplots(2, 1, figsize=(10, 7), sharex=True)
    minutes = [float(row[0])*60 for row in rows]
    axes[0].plot(minutes, [float(row[1]) for row in rows], color='tab:blue')
    axes[1].plot(minutes, [float(row[2]) for row in rows], color='tab:green')
    axes[0].set(ylabel='Speed (km/h)', title='VED trip 1025: speed and fuel-rate drive cycle')
    axes[1].set(ylabel='Fuel rate (L/h)', xlabel='Elapsed time (minutes)')
    for ax in axes:
        ax.grid(alpha=.3)
    fig.tight_layout()
    fig.savefig(ROOT/'outputs/graphs/drive_cycle_speed_fuel_rate.png', dpi=150)
    plt.close(fig)
    comparison = load_route_comparison(collected)
    if comparison is not None:
        plt.close(plot_route_comparison(comparison, ROOT))
    else:
        (ROOT/'outputs/graphs/own_route_speed_fuel_rate.png').unlink(missing_ok=True)
        print('Route plot skipped: comparison CSVs are empty.', flush=True)
    plt.close(plot_simulation(analyse_simulation(ROOT), ROOT))
    print('Saved graphs in outputs/graphs.', flush=True)


def execute_notebook():
    # A dedicated temporary kernelspec ensures Jupyter uses this very venv.
    import json
    import nbformat
    with tempfile.TemporaryDirectory(prefix='na-gui-kernel-') as folder:
        spec = Path(folder)/'kernels/na-project-venv'
        spec.mkdir(parents=True)
        (spec/'kernel.json').write_text(json.dumps({
            'argv': [sys.executable, '-m', 'ipykernel_launcher', '-f', '{connection_file}'],
            'display_name': 'NA project venv', 'language': 'python'}))
        prior = os.environ.get('JUPYTER_PATH', '')
        os.environ['JUPYTER_PATH'] = folder + (os.pathsep + prior if prior else '')
        from nbclient import NotebookClient
        source = ROOT/'notebooks/Fuel_Consumption_Analysis.ipynb'
        notebook = nbformat.read(source, as_version=4)
        client = NotebookClient(notebook, timeout=600, kernel_name='na-project-venv',
                                resources={'metadata': {'path': str(source.parent)}},
                                on_cell_start=lambda cell, cell_index: print(
                                    f'Notebook cell {cell_index + 1}/{len(notebook.cells)}', flush=True))
        print('Executing every notebook cell. This can take a few minutes.', flush=True)
        client.execute()
        target = ROOT/'outputs/notebooks/Fuel_Consumption_Analysis.executed.ipynb'
        target.parent.mkdir(parents=True, exist_ok=True)
        nbformat.write(notebook, target)
        print(f'Notebook passed. Saved executed copy: {target}', flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['analysis', 'plots', 'tests', 'notebook',
                                         'all', 'import', 'download', 'archive'])
    parser.add_argument('--collected-dir', type=Path, default=ROOT/'data/collected')
    parser.add_argument('--archive', type=Path)
    parser.add_argument('--skip-notebook', action='store_true')
    args = parser.parse_args()
    if (args.action == 'all' and not args.skip_notebook
            and args.collected_dir.resolve() != ROOT/'data/collected'):
        raise ValueError('Use --skip-notebook for custom CSVs; the notebook documents the bundled public data.')
    stages = ['tests', 'analysis', 'plots'] if args.action == 'all' else [args.action]
    if args.action == 'all' and not args.skip_notebook:
        stages.append('notebook')
    for stage in stages:
        print(f'\n--- {stage.upper()} ---', flush=True)
        if stage == 'analysis':
            run_script('fuel_analysis.py', '--collected-dir', args.collected_dir)
        elif stage == 'plots':
            make_plots(args.collected_dir)
        elif stage == 'tests':
            subprocess.run([sys.executable, '-m', 'unittest', 'discover', '-s', 'tests', '-v'],
                           cwd=ROOT, check=True)
        elif stage == 'notebook':
            execute_notebook()
        elif stage == 'import':
            run_script('import_opel_data.py')
        elif stage == 'download':
            run_script('download_public_dataset.py')
        elif stage == 'archive':
            if args.archive is None:
                raise ValueError('Choose a source ZIP archive first.')
            run_script('download_public_dataset.py', '--archive', args.archive)
    print('\nRequested workflow completed successfully.', flush=True)


if __name__ == '__main__':
    def terminate(signum, frame):
        # Let nbclient's cleanup close its kernel when the GUI cancels a job.
        raise KeyboardInterrupt
    signal.signal(signal.SIGTERM, terminate)
    try:
        main()
    except KeyboardInterrupt:
        print('\nStopped by user. Interrupted jobs may leave partial outputs.', flush=True)
        raise SystemExit(130)
    except Exception as error:
        print(f'\nFAILED: {error}', file=sys.stderr, flush=True)
        raise SystemExit(1)
