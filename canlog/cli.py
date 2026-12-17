from __future__ import annotations

import argparse
import csv

from .analysis import active_faults, bus_summary, signal_series
from .j1939 import SIGNALS
from .parsers import parse_log
from .plot import plot_signals
from .sample import generate


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(prog="canlog", description="Decode and plot J1939 CAN logs")
    sub = p.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("summary", help="frame counts, message periods, max gaps")
    s.add_argument("log")

    pl = sub.add_parser("plot", help="plot decoded signals to a PNG")
    pl.add_argument("log")
    pl.add_argument("-s", "--signals", nargs="+", default=["engine_speed", "vehicle_speed", "coolant_temp"])
    pl.add_argument("-o", "--out", default="plot.png")

    d = sub.add_parser("dm1", help="list active diagnostic trouble codes")
    d.add_argument("log")

    e = sub.add_parser("export", help="export decoded signals to CSV")
    e.add_argument("log")
    e.add_argument("-o", "--out", default="signals.csv")

    g = sub.add_parser("sample", help="generate a synthetic demo log")
    g.add_argument("-o", "--out", default="sample.log")

    sub.add_parser("signals", help="list supported signals")

    a = p.parse_args(argv)

    if a.cmd == "signals":
        for sig in SIGNALS.values():
            print(f"{sig.name:15} SPN {sig.spn:<4} PGN 0x{sig.pgn:04X}  [{sig.unit}]")
    elif a.cmd == "sample":
        with open(a.out, "w") as fh:
            fh.write("\n".join(generate()) + "\n")
        print(f"Wrote synthetic log to {a.out}")
    elif a.cmd == "summary":
        info = bus_summary(parse_log(a.log))
        print(f"{info['frames']} frames over {info['duration_s']} s")
        print(f"{'ID':10} {'PGN':8} {'count':>7} {'period ms':>10} {'max gap ms':>11}")
        for r in info["ids"]:
            print(f"{r['id']:10} {r['pgn']:8} {r['count']:>7} {r['period_ms']:>10} {r['max_gap_ms']:>11}")
    elif a.cmd == "plot":
        plot_signals(parse_log(a.log), a.signals, a.out)
        print(f"Saved {a.out}")
    elif a.cmd == "dm1":
        frames = parse_log(a.log)
        faults = active_faults(frames)
        if not faults:
            print("No active DTCs.")
        for f in faults:
            print(f"t={f.timestamp - frames[0].timestamp:7.2f}s  SA 0x{f.source_address:02X}  SPN {f.spn}  FMI {f.fmi}  OC {f.occurrence}")
    elif a.cmd == "export":
        series = signal_series(parse_log(a.log))
        with open(a.out, "w", newline="") as fh:
            w = csv.writer(fh)
            w.writerow(["signal", "time_s", "value"])
            for name, (ts, vs) in series.items():
                for t, v in zip(ts, vs):
                    w.writerow([name, f"{t:.6f}", f"{v:.4f}"])
        print(f"Wrote {a.out}")


if __name__ == "__main__":
    main()
