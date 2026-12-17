"""Turn frames into per-signal time series and bus statistics."""
from __future__ import annotations

import statistics
from collections import defaultdict

from .j1939 import DTC, decode_dm1, decode_frame, pgn_from_id
from .parsers import Frame


def signal_series(frames: list[Frame]) -> dict[str, tuple[list[float], list[float]]]:
    t0 = frames[0].timestamp
    series: dict[str, tuple[list[float], list[float]]] = defaultdict(lambda: ([], []))
    for f in frames:
        for name, val in decode_frame(f).items():
            ts, vs = series[name]
            ts.append(f.timestamp - t0)
            vs.append(val)
    return dict(series)


def active_faults(frames: list[Frame]) -> list[DTC]:
    """First sighting of each distinct (source, SPN, FMI)."""
    seen, out = set(), []
    for f in frames:
        for dtc in decode_dm1(f):
            key = (dtc.source_address, dtc.spn, dtc.fmi)
            if key not in seen:
                seen.add(key)
                out.append(dtc)
    return out


def bus_summary(frames: list[Frame]) -> dict:
    duration = frames[-1].timestamp - frames[0].timestamp
    by_id: dict[str, list[float]] = defaultdict(list)
    for f in frames:
        by_id[f.id_hex].append(f.timestamp)
    rows = []
    for id_hex, stamps in sorted(by_id.items()):
        gaps = [b - a for a, b in zip(stamps, stamps[1:])]
        can_id = int(id_hex, 16)
        ext = len(id_hex) == 8
        rows.append(
            {
                "id": id_hex,
                "pgn": f"0x{pgn_from_id(can_id):04X}" if ext else "-",
                "count": len(stamps),
                "period_ms": round(statistics.mean(gaps) * 1000, 1) if gaps else None,
                "max_gap_ms": round(max(gaps) * 1000, 1) if gaps else None,
            }
        )
    return {"frames": len(frames), "duration_s": round(duration, 3), "ids": rows}
