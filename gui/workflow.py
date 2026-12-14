"""GUI jobs, also executable without a desktop for verification."""
import argparse
import csv
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from gui.presentation import is_default_collected

_UNSET = object()


def preview_csv(path, limit=300):
    """Read a bounded preview; do not load large result tables into the GUI."""
    return csv_page(path, page=0, size=limit)


def csv_page(path, page=0, size=150):
    """Return one page and whether another exists, preserving CSV quoting."""
    if page < 0 or size < 1:
        raise ValueError('Page must be nonnegative and size positive.')
    from itertools import islice
    with Path(path).open(newline='', encoding='utf-8-sig') as stream:
        reader = csv.reader(stream)
        header = next(reader, [])
        rows = list(islice(reader, page * size, (page + 1) * size + 1))
    return header, rows[:size], len(rows) > size


def run_script(script, *args):
    subprocess.run([sys.executable, '-u', str(ROOT / script), *map(str, args)],
                   cwd=ROOT, check=True)


def trapezoid_example(time_s, rates, target, title):
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(10.5, 4.4))
    for i in range(len(time_s) - 1):
        ax.fill_between(time_s[i:i + 2], rates[i:i + 2], alpha=0.35,
                        color='tab:blue' if i % 2 == 0 else 'tab:orange', edgecolor='white')
    ax.plot(time_s, rates, 'o-', color='#164e63', label='Actual recorded fuel-rate readings')
    ax.set(xlabel='Elapsed time (seconds)', ylabel='Fuel rate (L/h)', title=title, ylim=(0, None))
    ax.text(0.02, 0.03, 'Each shaded piece is one trapezoid. Rate × elapsed hours gives litres.',
            transform=ax.transAxes, fontsize=9)
    ax.legend(loc='upper right')
    ax.grid(alpha=0.2)
    fig.tight_layout()
    fig.savefig(target, dpi=150)
    plt.close(fig)


def make_plots(collected, *, comparison=_UNSET, ved_ready=False):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from fuel_analysis import analyse_ved, load_route_comparison
    from plot_actual_comparison import plot_route_comparison

    if not ved_ready:
        analyse_ved(ROOT)
    _, rows, _ = preview_csv(ROOT / 'outputs/results/fuel_consumption_data_table.csv', limit=1000)
    fig, axes = plt.subplots(2, 1, figsize=(10.5, 5.6), sharex=True)
    minutes = [float(row[0]) * 60 for row in rows]
    axes[0].plot(minutes, [float(row[1]) for row in rows], color='tab:blue')
    axes[1].plot(minutes, [float(row[2]) for row in rows], color='tab:green')
    axes[0].set(ylabel='Speed (km/h)', title='VED trip 1025: speed and fuel-rate drive cycle')
    axes[1].set(ylabel='Fuel rate (L/h)', xlabel='Elapsed time (minutes)')
    for ax in axes:
        ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(ROOT / 'outputs/graphs/drive_cycle_speed_fuel_rate.png', dpi=150)
    plt.close(fig)
    trapezoid_example([float(row[0]) * 3600 for row in rows[:6]],
                      [float(row[2]) for row in rows[:6]],
                      ROOT / 'outputs/graphs/ved_trapezoids.png',
                      'VED: the first five trapezoids from real readings')
    if comparison is _UNSET:
        comparison = load_route_comparison(collected)
    if comparison is not None:
        plt.close(plot_route_comparison(comparison, ROOT))
        first_session = comparison['records'][0]['segment']
        first = [row for row in comparison['records'] if row['segment'] == first_session][:6]
        trapezoid_example([row['time_s'] - first[0]['time_s'] for row in first],
                          [row['rate_lph'] for row in first],
                          ROOT / 'outputs/graphs/opel_trapezoids.png',
                          'Refill comparison: first recorded fuel trapezoids')
    else:
        (ROOT / 'outputs/graphs/own_route_speed_fuel_rate.png').unlink(missing_ok=True)
        (ROOT / 'outputs/graphs/opel_trapezoids.png').unlink(missing_ok=True)
        print('Route plot skipped: comparison CSVs are empty.', flush=True)
    state = ROOT / 'outputs/gui_run.json'
    state.parent.mkdir(parents=True, exist_ok=True)
    state.write_text(json.dumps({'collected_dir': str(Path(collected).resolve()),
                                 'completed_at': datetime.now(timezone.utc).isoformat()}, indent=2) + '\n',
                     encoding='utf-8')
    print('Saved graphs in outputs/graphs.', flush=True)


def real_analysis(collected):
    from fuel_analysis import analyse_ved, load_route_comparison, route_summary_rows, write_route_results
    print('\n=== VED: SHORT RECORDED TRIP ===', flush=True)
    fuel, distance, count = analyse_ved(ROOT)
    print(f'Real VED trip: {count} readings; estimated {fuel:.6f} L over {distance:.3f} km.', flush=True)
    print('No matching pump-refill record is available for this VED trip.', flush=True)
    comparison = load_route_comparison(collected)
    write_route_results(comparison, ROOT / 'outputs/results')
    title = ('OPEL: PUBLISHED REFILL COMPARISON' if comparison and
             comparison.get('provenance', {}).get('reference_kind') == 'published_pump_refill'
             else 'ROUTE: REFILL COMPARISON')
    print(f'\n=== {title} ===', flush=True)
    if comparison:
        for row in route_summary_rows(comparison):
            print(f"{row['quantity']}: {row['value']:.6f} {row['unit']}", flush=True)
    else:
        print('No refill comparison available: both input CSVs are empty.', flush=True)
    print('\n=== GENERATING GRAPHS FOR BOTH REAL EXAMPLES ===', flush=True)
    make_plots(collected, comparison=comparison, ved_ready=True)


def execute_notebook():
    # A dedicated temporary kernelspec ensures Jupyter uses this very venv.
    import nbformat
    prior = os.environ.get('JUPYTER_PATH')
    try:
        with tempfile.TemporaryDirectory(prefix='na-gui-kernel-') as folder:
            spec = Path(folder) / 'kernels/na-project-venv'
            spec.mkdir(parents=True)
            (spec / 'kernel.json').write_text(json.dumps({
                'argv': [sys.executable, '-m', 'ipykernel_launcher', '-f', '{connection_file}'],
                'display_name': 'NA project venv', 'language': 'python'}), encoding='utf-8')
            os.environ['JUPYTER_PATH'] = folder + (os.pathsep + prior if prior else '')
            from nbclient import NotebookClient
            source = ROOT / 'notebooks/Fuel_Consumption_Analysis.ipynb'
            notebook = nbformat.read(source, as_version=4)
            client = NotebookClient(notebook, timeout=600, kernel_name='na-project-venv',
                                    resources={'metadata': {'path': str(source.parent)}},
                                    on_cell_start=lambda cell, cell_index: print(
                                        f'Notebook cell {cell_index + 1}/{len(notebook.cells)}', flush=True))
            print('Executing every notebook cell. This can take a few minutes.', flush=True)
            client.execute()
            target = ROOT / 'outputs/notebooks/Fuel_Consumption_Analysis.executed.ipynb'
            target.parent.mkdir(parents=True, exist_ok=True)
            nbformat.write(notebook, target)
            print(f'Notebook passed. Saved executed copy: {target}', flush=True)
    finally:
        if prior is None:
            os.environ.pop('JUPYTER_PATH', None)
        else:
            os.environ['JUPYTER_PATH'] = prior


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['real', 'analysis', 'plots', 'tests', 'notebook',
                                         'all', 'import', 'download', 'archive'])
    parser.add_argument('--collected-dir', type=Path, default=ROOT / 'data/collected')
    parser.add_argument('--archive', type=Path)
    parser.add_argument('--skip-notebook', action='store_true')
    args = parser.parse_args()
    if args.action == 'all' and not args.skip_notebook and not is_default_collected(args.collected_dir):
        raise ValueError('Use --skip-notebook for custom CSVs; the notebook documents the bundled public data.')
    stages = ['tests', 'analysis', 'plots'] if args.action == 'all' else [args.action]
    if args.action == 'all' and not args.skip_notebook:
        stages.append('notebook')
    for stage in stages:
        print(f'\n--- {stage.upper()} ---', flush=True)
        if stage == 'analysis':
            run_script('fuel_analysis.py', '--collected-dir', args.collected_dir)
        elif stage == 'real':
            real_analysis(args.collected_dir)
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
