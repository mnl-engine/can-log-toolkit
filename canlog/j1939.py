"""Minimal SAE J1939 decoding: PGN extraction, a signal table, and DM1 fault parsing.

The signal table is intentionally small and easy to extend: add an entry to SIGNALS.
Scaling/offsets follow the published SAE J1939-71 definitions for these SPNs.
"""
from __future__ import annotations

from dataclasses import dataclass

from .parsers import Frame


@dataclass(frozen=True)
class Signal:
    name: str
    spn: int
    pgn: int
    start_byte: int  # 0-indexed
    length: int  # bytes (1 or 2)
    scale: float
    offset: float
    unit: str


SIGNALS: dict[str, Signal] = {
    s.name: s
    for s in [
        Signal("engine_speed", 190, 0xF004, 3, 2, 0.125, 0, "rpm"),  # EEC1
        Signal("actual_torque", 513, 0xF004, 2, 1, 1.0, -125, "%"),  # EEC1
        Signal("accel_pedal", 91, 0xF003, 1, 1, 0.4, 0, "%"),  # EEC2
        Signal("vehicle_speed", 84, 0xFEF1, 1, 2, 1 / 256, 0, "km/h"),  # CCVS
        Signal("coolant_temp", 110, 0xFEEE, 0, 1, 1.0, -40, "°C"),  # ET1
        Signal("fuel_rate", 183, 0xFEF2, 0, 2, 0.05, 0, "L/h"),  # LFE
    ]
}
PGN_DM1 = 0xFECA


def pgn_from_id(can_id: int) -> int:
    """Extract the PGN from a 29-bit J1939 identifier."""
    pf = (can_id >> 16) & 0xFF
    ps = (can_id >> 8) & 0xFF
    dp = (can_id >> 24) & 0x01
    edp = (can_id >> 25) & 0x01
    base = (edp << 17) | (dp << 16) | (pf << 8)
    # PDU1 (pf < 240): PS is a destination address, not part of the PGN
    return base if pf < 240 else base | ps


def source_address(can_id: int) -> int:
    return can_id & 0xFF


def _raw(data: bytes, start: int, length: int) -> int | None:
    if len(data) < start + length:
        return None
    raw = int.from_bytes(data[start : start + length], "little")
    # J1939 reserves the top values of a field for "error" / "not available"
    if (length == 1 and raw >= 0xFB) or (length == 2 and raw >= 0xFB00):
        return None
    return raw


def decode_frame(frame: Frame) -> dict[str, float]:
    """Return {signal_name: physical_value} for every known signal in this frame."""
    if not frame.extended:
        return {}
    pgn = pgn_from_id(frame.can_id)
    out: dict[str, float] = {}
    for sig in SIGNALS.values():
        if sig.pgn != pgn:
            continue
        raw = _raw(frame.data, sig.start_byte, sig.length)
        if raw is not None:
            out[sig.name] = raw * sig.scale + sig.offset
    return out


@dataclass(frozen=True)
class DTC:
    timestamp: float
    source_address: int
    spn: int
    fmi: int
    occurrence: int


def decode_dm1(frame: Frame) -> list[DTC]:
    """Decode active diagnostic trouble codes from a DM1 message (single frame)."""
    if not frame.extended or pgn_from_id(frame.can_id) != PGN_DM1:
        return []
    d, dtcs = frame.data, []
    for i in range(2, len(d) - 3, 4):
        b = d[i : i + 4]
        spn = b[0] | (b[1] << 8) | ((b[2] >> 5) << 16)
        fmi = b[2] & 0x1F
        oc = b[3] & 0x7F
        if spn == 0 and fmi == 0:
            continue  # "no active DTC" placeholder
        if spn == 0x7FFFF:
            continue  # not available
        dtcs.append(DTC(frame.timestamp, source_address(frame.can_id), spn, fmi, oc))
    return dtcs
