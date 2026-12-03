"""Host tests of the dump tool tests/host/qspi_dump/qspi_dump.py against a fake firmware (unit/hil_fake.py).

No board: the fake firmware answers QSPI_DUMP from a fake flash, right or
wrong on purpose. Each test checks that the tool writes exactly the flash
bytes, in binary or Intel HEX, stops at the first block that protocol.md
section 6.27 does not allow with the address to resume from, and returns
the exit status its help gives. The Intel HEX files are read back by a small
reader written here, not by the tool's code.

Not tested here: the real serial port, the CMake reset target and the duration of a dump,
checked on the board (the duration by test_qspi.py::test_qspi_dump_duration).

Version: 1.1
Date: 03/12/2026
Author: Z. BEN-AKKA
History:
  1.0  01/12/2026  Initial version.
  1.1  03/12/2026  Docstrings: reset is a CMake target.
"""

import io
import sys
import zlib
from pathlib import Path

import pytest

from adapters.board import Board
from adapters.outcomes import FunctionalError, ProtocolFailure
from adapters.serial_adapter import SerialAdapter
from unit.hil_fake import FakePort, firmware, flash_bytes

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "qspi_dump"))
import qspi_dump  # noqa: E402

pytestmark = pytest.mark.unit

BANNER = b"READY name=hil-bench fw=2.0.0 proto=2.0 build=abc1234 reset=PIN reset_flags=0x04000000\r\n"
WITH_DUMP = ("HELLO", "CAPS", "QSPI_DUMP")
START = 0x00FF0000  # Test area, protocol.md section 6.6
BLOCK = 4096  # Bytes per QSPI_DUMP, section 6.27
FLASH_END = 0x01000000


class FakeProgrammer:
    """The reset target: the fake firmware sends its banner."""

    def __init__(self, port: FakePort):
        self.port = port

    def reset(self) -> None:
        self.port.incoming += BANNER


def session(responder) -> tuple:
    """An identified board on the fake firmware, as open_board() leaves it; returns (adapter, board, port)."""
    port = FakePort(responder)
    adapter = SerialAdapter(port, 0.3)
    board = Board(adapter, FakeProgrammer(port), 1.0, 0.0)
    board.start_session()
    board.identify()
    board.capabilities()
    return adapter, board, port


def on_nth_dump(nth: int, change):
    """Fake firmware whose nth QSPI_DUMP answer goes through change(lines)."""
    base = firmware(commands=WITH_DUMP)
    count = [0]

    def respond(line: str) -> bytes:
        answer = base(line)
        if "command=QSPI_DUMP" not in line:
            return answer
        count[0] += 1
        if count[0] != nth:
            return answer
        lines = answer.decode().split("\r\n")[:-1]
        return "".join(f"{text}\r\n" for text in change(lines)).encode()

    return respond


def flip_last_digit(line: str) -> str:
    return line[:-1] + ("0" if line[-1] != "0" else "1")


# Answers of the 2nd block that section 6.27 does not allow; lines are DATA..., RESULT, END
WRONG_ANSWERS = {
    "corrupt-byte": (lambda lines: [flip_last_digit(lines[0])] + lines[1:], FunctionalError),
    "missing-line": (lambda lines: lines[1:], FunctionalError),
    "wrong-addr": (lambda lines: [lines[0].replace("addr=0x00FF1000", "addr=0x00FF1020")] + lines[1:],
                   FunctionalError),
    "lowercase": (lambda lines: [lines[0].replace(lines[0].split("data=")[1], lines[0].split("data=")[1].lower())]
                  + lines[1:], FunctionalError),
    "wrong-crc": (lambda lines: lines[:-2] + [flip_last_digit(lines[-2]), lines[-1]], FunctionalError),
    "status-err": (lambda lines: [lines[-2].split(" status")[0] + " status=ERR code=DEVICE_TIMEOUT", lines[-1]],
                   FunctionalError),
    "no-answer": (lambda lines: [], ProtocolFailure),
}


def read_ihex(text: bytes) -> tuple:
    """Return (first address, bytes) of a contiguous Intel HEX file; assert its record format."""
    assert text.endswith(b"\r\n")
    lines = text.decode("ascii").split("\r\n")[:-1]
    upper, first, data, ends = 0, None, b"", 0
    for line in lines:
        assert line.startswith(":") and line == line.upper() and not ends
        record = bytes.fromhex(line[1:])
        assert sum(record) & 0xFF == 0, f"checksum of {line}"
        count, offset, kind, payload = record[0], int.from_bytes(record[1:3], "big"), record[3], record[4:-1]
        assert count == len(payload)
        if kind == 0x04:
            assert (count, offset) == (2, 0)
            upper = int.from_bytes(payload, "big")
        elif kind == 0x00:
            assert 1 <= count <= 16 and offset + count <= 0x10000  # A record stays in its 64 KB segment
            addr = (upper << 16) + offset
            if first is None:
                first = addr
            assert addr == first + len(data), f"gap before {line}"
            data += payload
        else:
            assert (kind, count, offset) == (0x01, 0, 0)
            ends += 1
    assert ends == 1 and lines[-1] == ":00000001FF"
    return first, data


def run_main(monkeypatch, capsys, responder, argv: list) -> tuple:
    """Exit status, stdout and stderr of main(argv) with open_board() on the fake firmware."""
    def fake_open_board(config, port):
        adapter, board, _ = session(responder)
        board.require("QSPI_DUMP")
        return adapter, board

    monkeypatch.setattr(qspi_dump, "open_board", fake_open_board)
    try:
        status = qspi_dump.main(argv)
    except SystemExit as stop:  # argparse usage errors
        status = stop.code
    captured = capsys.readouterr()
    return status, captured.out, captured.err


@pytest.mark.parametrize("addr, n", [
    (START, 1), (START, BLOCK), (START, BLOCK + 1), (START, 3 * BLOCK + 5), (FLASH_END - BLOCK - 1, BLOCK + 1),
    (0, 40),
], ids=["1", "4096", "4097", "3-blocks-and-5", "flash-end", "address-0"])
def test_dump_lengths(addr, n):
    _, board, port = session(firmware(commands=WITH_DUMP))
    out = io.BytesIO()
    progress = []
    crc = qspi_dump.dump(board, addr, n, out, lambda done, length: progress.append((done, length)))
    assert out.getvalue() == flash_bytes(addr, n)
    assert crc == zlib.crc32(flash_bytes(addr, n))
    assert sum("command=QSPI_DUMP" in line for line in port.written) == -(-n // BLOCK)
    assert progress[-1] == (n, n)


@pytest.mark.parametrize("name", WRONG_ANSWERS)
def test_dump_stops_at_the_failing_block(name):
    change, cause = WRONG_ANSWERS[name]
    _, board, _ = session(on_nth_dump(2, change))
    out = io.BytesIO()
    with pytest.raises(qspi_dump.DumpFailed) as failure:
        qspi_dump.dump(board, START, 3 * BLOCK, out)
    assert failure.value.addr == START + BLOCK
    assert isinstance(failure.value.cause, cause)
    assert out.getvalue() == flash_bytes(START, BLOCK)  # Every checked byte before the failing block


def test_ihex_one_byte(monkeypatch, capsys, tmp_path):
    path = tmp_path / "one.hex"
    status, _, _ = run_main(monkeypatch, capsys, firmware(commands=WITH_DUMP),
                            ["--addr", "0x00FF0000", "--len", "1", "--out", str(path)])
    assert status == 0
    assert path.read_bytes() == b":0200000400FFFB\r\n:01000000FF00\r\n:00000001FF\r\n"
    assert flash_bytes(START, 1) == b"\xff"


@pytest.mark.parametrize("addr, n, base", [
    (START, BLOCK + 1, 0), (START, 3 * BLOCK + 5, 0), (0x00FEF000, 2 * BLOCK, 0), (0x00FEFFF8, BLOCK, 0),
    (START, BLOCK + 1, 0x90000000), (0x00FFF000, BLOCK, 0x90000000), (0x00FFFF00, 256, 0xFF000000),
], ids=["4097", "3-blocks-and-5", "across-64k", "across-64k-unaligned", "base-0x90000000",
        "base-flash-end", "base-up-to-0xFFFFFFFF"])
def test_ihex_round_trip(monkeypatch, capsys, tmp_path, addr, n, base):
    path = tmp_path / "dump.hex"
    argv = ["--addr", hex(addr), "--len", str(n), "--out", str(path)] + (["--base", hex(base)] if base else [])
    status, _, err = run_main(monkeypatch, capsys, firmware(commands=WITH_DUMP), argv)
    assert status == 0, err
    assert read_ihex(path.read_bytes()) == (base + addr, flash_bytes(addr, n))
    assert f"crc32=0x{zlib.crc32(flash_bytes(addr, n)):08X}" in err


def test_ihex_partial_file(monkeypatch, capsys, tmp_path):
    path = tmp_path / "partial.hex"
    status, _, err = run_main(monkeypatch, capsys, on_nth_dump(2, WRONG_ANSWERS["no-answer"][0]),
                              ["--addr", "0x00FF0000", "--len", str(3 * BLOCK), "--out", str(path)])
    assert status == 3
    assert read_ihex(path.read_bytes()) == (START, flash_bytes(START, BLOCK))  # Ends with the EOF record
    assert "Resume with: --addr 0x00FF1000 --len 8192" in err


def test_main_binary_file(monkeypatch, capsys, tmp_path):
    path = tmp_path / "area.bin"
    status, _, err = run_main(monkeypatch, capsys, firmware(commands=WITH_DUMP),
                              ["--addr", "0x00FF0000", "--len", "65536", "--out", str(path)])
    assert status == 0
    assert path.read_bytes() == flash_bytes(START, 65536)
    assert "65536 bytes from 0x00FF0000 in" in err
    assert f"crc32=0x{zlib.crc32(flash_bytes(START, 65536)):08X}" in err


def test_main_corrupt_dump(monkeypatch, capsys, tmp_path):
    path = tmp_path / "area.bin"
    status, _, err = run_main(monkeypatch, capsys, on_nth_dump(3, WRONG_ANSWERS["corrupt-byte"][0]),
                              ["--addr", "0x00FF0000", "--len", str(4 * BLOCK), "--out", str(path)])
    assert status == 1
    assert "FUNCTIONAL_ERROR" in err
    assert f"{path} holds the 8192 bytes before 0x00FF2000" in err
    assert "Resume with: --addr 0x00FF2000 --len 8192" in err
    assert path.read_bytes() == flash_bytes(START, 2 * BLOCK)


def test_main_timeout(monkeypatch, capsys, tmp_path):
    status, _, err = run_main(monkeypatch, capsys, on_nth_dump(2, WRONG_ANSWERS["no-answer"][0]),
                              ["--addr", "0x00FF0000", "--len", str(2 * BLOCK), "--out", str(tmp_path / "a.bin")])
    assert status == 3
    assert "PROTOCOL_FAILURE" in err
    assert "Resume with: --addr 0x00FF1000 --len 4096" in err


def test_main_without_qspi_dump(monkeypatch, capsys):
    status, out, err = run_main(monkeypatch, capsys, firmware(commands=("HELLO", "CAPS")), ["--len", "16"])
    assert status == 3
    assert "UNSUPPORTED_COMMAND" in err
    assert out == ""


def test_main_hexdump(monkeypatch, capsys):
    status, out, _ = run_main(monkeypatch, capsys, firmware(commands=WITH_DUMP), ["--addr", "0x00FF0000",
                                                                                  "--len", "40"])
    assert status == 0
    assert out.splitlines() == qspi_dump.hexdump(START, flash_bytes(START, 40)).splitlines()
    assert len(out.splitlines()) == 3


@pytest.mark.parametrize("name, fmt, is_hex", [
    ("a.bin", "hex", True), ("a.hex", "bin", False), ("A.HEX", None, True), ("a.dat", None, False),
], ids=["hex-on-bin", "bin-on-hex", "uppercase-HEX", "other-extension"])
def test_main_format(monkeypatch, capsys, tmp_path, name, fmt, is_hex):
    path = tmp_path / name
    argv = ["--addr", "0x00FF0000", "--len", "64", "--out", str(path)] + (["--format", fmt] if fmt else [])
    assert run_main(monkeypatch, capsys, firmware(commands=WITH_DUMP), argv)[0] == 0
    if is_hex:
        assert read_ihex(path.read_bytes()) == (START, flash_bytes(START, 64))
    else:
        assert path.read_bytes() == flash_bytes(START, 64)


@pytest.mark.parametrize("argv", [
    ["--len", "0", "--out", "x.bin"],
    ["--addr", "0x00FFFFFF", "--len", "2", "--out", "x.bin"],
    ["--len", "4097"],
    ["--addr", "0x01000000", "--len", "1"],
    ["--len", "zz"],
    ["--len", "16", "--format", "hex"],
    ["--len", "16", "--base", "0x90000000"],
    ["--len", "16", "--out", "x.hex", "--format", "ihex"],
    ["--addr", "0x00FFFF00", "--len", "256", "--out", "x.hex", "--base", "0xFF000001"],
], ids=["len-0", "past-flash-end", "hexdump-over-4096", "addr-past-flash", "len-not-a-number",
        "format-without-out", "base-without-out", "unknown-format", "base-past-0xFFFFFFFF"])
def test_usage_errors(monkeypatch, capsys, argv):
    status, out, _ = run_main(monkeypatch, capsys, firmware(commands=WITH_DUMP), argv)
    assert status == 2
    assert out == ""


def test_bad_output_path(monkeypatch, capsys, tmp_path):
    status, _, err = run_main(monkeypatch, capsys, firmware(commands=WITH_DUMP),
                              ["--len", "16", "--out", str(tmp_path / "missing" / "x.bin")])
    assert status == 2
    assert "Output error" in err


def test_hexdump():
    data = bytes(range(0x41, 0x41 + 20)) + b"\x00\xff\x20\x7e"
    assert qspi_dump.hexdump(0x00FF0010, data).splitlines() == [
        "0x00FF0010  41 42 43 44 45 46 47 48 49 4A 4B 4C 4D 4E 4F 50  ABCDEFGHIJKLMNOP",
        "0x00FF0020  51 52 53 54 00 FF 20 7E                          QRST.. ~",
    ]
