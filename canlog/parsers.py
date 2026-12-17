"""Log parsers. Supports SocketCAN `candump -L` logs and simple CSV logs."""
from __future__ import annotations

import csv
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Iterator

# (1609459200.123456) can0 0CF00400#0000007D00000000
_CANDUMP = re.compile(
    r"\(\s*(?P<ts>\d+(?:\.\d+)?)\s*\)\s+(?P<ch>\S+)\s+(?P<id>[0-9A-Fa-f]+)#(?P<data>[0-9A-Fa-f]*)\s*$"
)


@dataclass(frozen=True)
class Frame:
    timestamp: float  # seconds
    channel: str
    can_id: int
    data: bytes
    extended: bool

    @property
    def id_hex(self) -> str:
        return f"{self.can_id:08X}" if self.extended else f"{self.can_id:03X}"


def _parse_candump(path: Path) -> Iterator[Frame]:
    with path.open() as fh:
        for line in fh:
            m = _CANDUMP.match(line.strip())
            if not m:
                continue  # skips comments, CAN FD (##) lines, malformed lines
            raw_id = m["id"]
            yield Frame(
                timestamp=float(m["ts"]),
                channel=m["ch"],
                can_id=int(raw_id, 16),
                data=bytes.fromhex(m["data"]),
                extended=len(raw_id) > 3,
            )


def _parse_csv(path: Path) -> Iterator[Frame]:
    """CSV with header: timestamp,channel,id,data (id/data in hex)."""
    with path.open(newline="") as fh:
        for row in csv.DictReader(fh):
            raw_id = row["id"].replace("0x", "")
            yield Frame(
                timestamp=float(row["timestamp"]),
                channel=row.get("channel", "can0"),
                can_id=int(raw_id, 16),
                data=bytes.fromhex(row["data"].replace(" ", "")),
                extended=len(raw_id) > 3,
            )


def parse_log(path: str | Path) -> list[Frame]:
    path = Path(path)
    parser = _parse_csv if path.suffix.lower() == ".csv" else _parse_candump
    frames = list(parser(path))
    if not frames:
        raise ValueError(f"No CAN frames found in {path}")
    return frames
