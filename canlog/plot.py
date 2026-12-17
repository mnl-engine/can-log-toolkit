from __future__ import annotations

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

from .analysis import active_faults, signal_series
from .j1939 import SIGNALS
from .parsers import Frame


def plot_signals(frames: list[Frame], names: list[str], out_path: str) -> None:
    series = signal_series(frames)
    missing = [n for n in names if n not in series]
    if missing:
        raise SystemExit(f"Signals not found in log: {', '.join(missing)}. Found: {', '.join(sorted(series))}")
    t0 = frames[0].timestamp
    faults = active_faults(frames)

    fig, axes = plt.subplots(len(names), 1, sharex=True, figsize=(10, 2.4 * len(names)), squeeze=False)
    for ax, name in zip(axes[:, 0], names):
        ts, vs = series[name]
        sig = SIGNALS[name]
        ax.plot(ts, vs, linewidth=1.2)
        ax.set_ylabel(f"{name}\n[{sig.unit}]")
        ax.grid(alpha=0.3)
        for d in faults:
            ax.axvline(d.timestamp - t0, color="red", linestyle="--", alpha=0.6)
    if faults:
        d = faults[0]
        axes[0, 0].annotate(
            f"DM1: SPN {d.spn} / FMI {d.fmi}",
            xy=(d.timestamp - t0, axes[0, 0].get_ylim()[1]),
            xytext=(6, -14), textcoords="offset points", color="red", fontsize=9,
        )
    axes[-1, 0].set_xlabel("time [s]")
    fig.suptitle("J1939 signal plot", y=0.995)
    fig.tight_layout()
    fig.savefig(out_path, dpi=150)
    plt.close(fig)
