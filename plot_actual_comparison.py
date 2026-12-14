"""Plot logged speed/fuel and the matching published or measured refill comparison."""
from itertools import groupby
from pathlib import Path
from fuel_analysis import ROOT, load_route_comparison


def plot_route_comparison(comparison, root=ROOT):
    import matplotlib.pyplot as plt

    if comparison is None:
        raise ValueError('No route/refill data is available.')
    published = comparison.get('provenance', {}).get('reference_kind') == 'published_pump_refill'
    title = ('Public Opel Corsa data: logged fuel estimate vs owner-reported pump refill'
             if published else 'Logged route: fuel estimate vs matching tank refill')
    fig, axes = plt.subplots(3, 1, figsize=(11.5, 7.5))
    fig.suptitle(title)
    elapsed_h = 0.0
    for _, records in groupby(comparison['records'], key=lambda row: row['segment']):
        records = list(records)
        start = records[0]['time_s']
        hours = [elapsed_h + (row['time_s'] - start) / 3600 for row in records]
        axes[0].plot(hours, [r['speed_kmh'] for r in records], color='tab:blue', linewidth=0.7)
        axes[1].plot(hours, [r['rate_lph'] for r in records], color='tab:green', linewidth=0.7)
        elapsed_h = hours[-1]
    axes[0].set(xlabel='Cumulative logged-session time (h); between-session gaps excluded',
                ylabel='Speed (km/h)')
    axes[1].set(xlabel='Cumulative logged-session time (h); between-session gaps excluded',
                ylabel='Fuel rate (L/h)')
    values = [comparison['estimated_fuel_l'], comparison['actual_fuel_purchased_l']]
    bars = axes[2].bar(['MAF/trim fuel estimate' if published else 'Integrated fuel estimate',
                        'Published pump litres' if published else 'Matching refill litres'],
                       values, color=['tab:green', 'tab:orange'])
    axes[2].bar_label(bars, labels=[f'{value:.6f} L' for value in values], padding=3)
    axes[2].set(ylabel='Total fuel (L)', ylim=(0, max(values) * 1.15),
                title=f"Difference relative to refill: {comparison['relative_difference_percent']:.4f}%")
    axes[0].set_ylim(bottom=0)
    axes[1].set_ylim(bottom=0)
    for ax in axes:
        ax.grid(axis='y', alpha=0.3)
    fig.tight_layout(rect=(0, 0, 1, 0.96))
    target = Path(root) / 'outputs/graphs/own_route_speed_fuel_rate.png'
    target.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(target, dpi=150)
    return fig


if __name__ == '__main__':
    import matplotlib.pyplot as plt
    result = load_route_comparison(ROOT / 'data/collected')
    plot_route_comparison(result)
    plt.show()
