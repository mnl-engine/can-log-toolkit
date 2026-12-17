from canlog.analysis import active_faults, bus_summary, signal_series
from canlog.j1939 import decode_dm1, decode_frame, pgn_from_id
from canlog.parsers import Frame, parse_log
from canlog.sample import generate


def mk(can_id, data):
    return Frame(0.0, "can0", can_id, bytes.fromhex(data), True)


def test_pgn_pdu2():
    assert pgn_from_id(0x0CF00400) == 0xF004  # EEC1


def test_pgn_pdu1_ignores_destination():
    assert pgn_from_id(0x18EA00FE) == 0xEA00  # request PGN, PS is destination


def test_engine_speed_decode():
    # 1500 rpm -> 12000 raw = 0x2EE0 little endian E0 2E
    out = decode_frame(mk(0x0CF00400, "FFFFFFE02EFFFFFF"))
    assert out["engine_speed"] == 1500.0


def test_vehicle_speed_decode():
    # 80 km/h -> 20480 = 0x5000
    out = decode_frame(mk(0x18FEF100, "FF0050FFFFFFFFFF"))
    assert abs(out["vehicle_speed"] - 80.0) < 1e-9


def test_not_available_is_dropped():
    assert "engine_speed" not in decode_frame(mk(0x0CF00400, "FFFFFFFFFFFFFFFF"))


def test_coolant_offset():
    assert decode_frame(mk(0x18FEEE00, "7DFFFFFFFFFFFFFF"))["coolant_temp"] == 85.0


def test_dm1_decode():
    # lamp, flash, SPN110 FMI16 OC1
    dtcs = decode_dm1(mk(0x18FECA00, "04FF6E001001FFFF"))
    assert dtcs and dtcs[0].spn == 110 and dtcs[0].fmi == 16 and dtcs[0].occurrence == 1


def test_sample_roundtrip(tmp_path):
    log = tmp_path / "s.log"
    log.write_text("\n".join(generate(duration=10, fault_at=5)) + "\n")
    frames = parse_log(log)
    series = signal_series(frames)
    assert {"engine_speed", "vehicle_speed", "coolant_temp"} <= set(series)
    assert active_faults(frames)[0].spn == 110
    assert bus_summary(frames)["frames"] == len(frames)
