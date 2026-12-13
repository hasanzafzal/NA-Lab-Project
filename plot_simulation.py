"""Plot the explicitly simulated validation case; requires Matplotlib."""
from pathlib import Path
from simulated_route import analyse_simulation
from fuel_analysis import ROOT


def plot_simulation(result, root=ROOT):
    import matplotlib.pyplot as plt

    rows = result["records"]
    minutes = [r["time_s"] / 60 for r in rows]
    fig, axes = plt.subplots(3, 1, figsize=(10, 10))
    fig.suptitle("SIMULATED delivery route — numerical validation, not a fuel purchase")
    axes[0].plot(minutes, [r["speed_kmh"] for r in rows], color="tab:blue")
    axes[0].set(xlabel="Elapsed time (minutes)", ylabel="Speed (km/h)")
    axes[1].plot(minutes, [r["fuel_rate_lph"] for r in rows], color="tab:green")
    axes[1].set(xlabel="Elapsed time (minutes)", ylabel="Fuel rate (L/h)")
    axes[0].set_ylim(bottom=0)
    axes[1].set_ylim(bottom=0)
    convergence = sorted(result["convergence"], key=lambda row: row["step_s"])
    axes[2].loglog([r["step_s"] for r in convergence],
                   [r["absolute_numerical_error_l"] for r in convergence], "o-", color="tab:purple")
    axes[2].set(xlabel="Sampling interval (seconds)", ylabel="Absolute numerical error (L)",
                title=f"Compared with the analytical model total: {result['metadata']['analytical_fuel_l']:.6f} L")
    for ax in axes:
        ax.grid(alpha=0.3)
    fig.tight_layout(rect=(0, 0, 1, 0.96))
    target = Path(root) / "outputs/graphs/simulated_delivery_route.png"
    target.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(target, dpi=150)
    return fig


if __name__ == "__main__":
    import matplotlib.pyplot as plt
    plot_simulation(analyse_simulation())
    plt.show()
