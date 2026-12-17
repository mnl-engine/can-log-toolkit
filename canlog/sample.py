"""Generate a SYNTHETIC J1939 drive-cycle log (candump -L format) for demos and tests."""
from __future__ import annotations

import math
import random

T0 = 1_700_000_000.0


def _id(pgn: int, sa: int = 0x00, prio: int = 6) -> int:
    pf = (pgn >> 8) & 0xFF
    ps = pgn & 0xFF
    dp = (pgn >> 16) & 1
    return (prio << 26) | (dp << 24) | (pf << 16) | (ps << 8) | sa


def _line(t: float, can_id: int, data: bytes) -> str:
    return f"({T0 + t:.6f}) can0 {can_id:08X}#{data.hex().upper()}"


def generate(duration: float = 60.0, seed: int = 1, fault_at: float = 35.0) -> list[str]:
    rng = random.Random(seed)
    lines = []
    t = 0.0
    while t < duration:
        # simple drive cycle: accelerate, cruise, brake
        phase = t / duration
        speed = max(0.0, 90 * math.sin(math.pi * min(phase * 1.2, 1.0)) ** 0.8 + rng.uniform(-0.3, 0.3))
        rpm = 650 + speed * 17 + rng.uniform(-8, 8)
        pedal = max(0.0, min(100.0, 20 + 60 * math.sin(math.pi * phase * 1.5) + rng.uniform(-2, 2)))
        torque = max(0.0, min(100.0, pedal * 0.8))
        coolant = 70 + 22 * (1 - math.exp(-t / 25))

        # EEC1 @ 100 ms (real ECUs send at 20 ms; slowed to keep the sample small)
        eec1 = bytearray([0xFF] * 8)
        eec1[2] = int(torque + 125) & 0xFF
        eec1[3:5] = int(rpm / 0.125).to_bytes(2, "little")
        lines.append(_line(t, _id(0xF004), bytes(eec1)))
        # EEC2 @ 100 ms
        eec2 = bytearray([0xFF] * 8)
        eec2[1] = int(pedal / 0.4) & 0xFF
        lines.append(_line(t, _id(0xF003), bytes(eec2)))
        # CCVS @ 100 ms
        ccvs = bytearray([0xFF] * 8)
        ccvs[1:3] = int(speed * 256).to_bytes(2, "little")
        lines.append(_line(t, _id(0xFEF1, sa=0x00), bytes(ccvs)))
        # ET1 @ 1 s
        if int(t * 10) % 10 == 0:
            et1 = bytearray([0xFF] * 8)
            et1[0] = int(coolant + 40) & 0xFF
            lines.append(_line(t, _id(0xFEEE), bytes(et1)))
            lfe = bytearray([0xFF] * 8)
            lfe[0:2] = int((2 + pedal * 0.6) / 0.05).to_bytes(2, "little")
            lines.append(_line(t, _id(0xFEF2), bytes(lfe)))
            # DM1 @ 1 s: lamps off until fault_at, then SPN 110 (coolant) FMI 16 (moderately high)
            dm1 = bytearray([0x00, 0xFF, 0, 0, 0, 0, 0xFF, 0xFF])
            if t >= fault_at:
                spn, fmi, oc = 110, 16, 1
                dm1[0] = 0x04  # amber warning lamp
                dm1[2] = spn & 0xFF
                dm1[3] = (spn >> 8) & 0xFF
                dm1[4] = ((spn >> 16) << 5) | fmi
                dm1[5] = oc
            else:
                dm1[2:6] = bytes([0, 0, 0, 0])
            lines.append(_line(t, _id(0xFECA), bytes(dm1)))
        t = round(t + 0.1, 3)
    return lines
