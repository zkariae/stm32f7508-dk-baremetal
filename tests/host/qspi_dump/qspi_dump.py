#!/usr/bin/env python3
"""Read the QSPI flash of the board with QSPI_DUMP, into a file or as a hexdump.

The board must run hil-bench at protocol 2.x (CMake target hil-bench-flash): the tool
resets it without flashing (CMake target reset), waits for the readiness banner,
checks HELLO and requires QSPI_DUMP in CAPS. It then reads addr to addr + len
in requests of at most 4096 bytes and checks each answer as protocol.md
section 6.27 asks of the host: one DATA record per 32 bytes, consecutive
addresses, len, and the CRC-32 of zlib. Each checked block is written at once,
so after a failure the file holds every byte before the reported address.
The file is binary, or Intel HEX for a .hex name or --format hex: 16 data
bytes per record, an extended linear address record at each 64 KB, and the
end-of-file record even after a failure. Its addresses are the flash addresses
plus --base (0x90000000 gives the memory-mapped addresses of the STM32F7).
Without --out, at most 4096 bytes are shown as a hexdump. The build is not
checked: the tool reads whatever hil-bench build is on the board.
At 115200 baud, 4096 bytes take about 1.2 s: 16 MB take about 80 minutes.
Serial settings, timeouts and CMake targets come from tests/host/config/bench.yaml.
Exit status: 0 dump complete, 1 wrong or refused dump, 2 usage or configuration
error, 3 bench error (port, reset, banner, protocol, command not supported).
Requires pyserial and PyYAML: python -m pip install pyserial pyyaml

Version: 1.1
Date: 03/12/2026
Author: Z. BEN-AKKA
History:
  1.0  01/12/2026  Initial version: dump the QSPI flash with QSPI_DUMP to a binary or Intel HEX file.
  1.1  03/12/2026  Docstring: the flash and reset targets are CMake targets.
"""

import argparse
import io
import sys
import time
import zlib
from pathlib import Path

try:
    import yaml
except ImportError:
    print("PyYAML is required: python -m pip install pyyaml", file=sys.stderr)
    raise SystemExit(2)

DUMP_DIR = Path(__file__).resolve().parent
HOST_DIR = DUMP_DIR.parent
REPO_ROOT = HOST_DIR.parents[1]
DEFAULT_CONFIG = HOST_DIR / "config" / "bench.yaml"  # Shared with hil/ and rx_check/

# The protocol adapters and the expected values of the HIL tests
sys.path.insert(0, str(HOST_DIR / "hil"))
from adapters.board import Board  # noqa: E402
from adapters.outcomes import FunctionalError, HilOutcome  # noqa: E402
from adapters.programmer import Programmer  # noqa: E402
from adapters.serial_adapter import PortBusy, SerialAdapter  # noqa: E402
from cases.expected import QSPI_DUMP_LINE, QSPI_DUMP_MAX, QSPI_FLASH_SIZE  # noqa: E402

SUPPORTED_SCHEMA = 1
HEXDUMP_WIDTH = 16  # Bytes per hexdump line
IHEX_DATA_MAX = 16  # Data bytes per Intel HEX record, as objcopy -O ihex writes them
IHEX_SEGMENT = 0x10000  # Bytes an extended linear address record covers
ADDRESS_LIMIT = 0x100000000  # Intel HEX addresses are 32 bits

EXIT_OK = 0
EXIT_DUMP = 1
EXIT_USAGE = 2
EXIT_BENCH = 3


class DumpMismatch(FunctionalError):
    """A QSPI_DUMP answer with status=OK that section 6.27 does not allow."""


class DumpFailed(Exception):
    """The dump stopped at addr; cause is the outcome of the failing request."""

    def __init__(self, addr: int, cause: HilOutcome):
        super().__init__(f"{cause} at 0x{addr:08X}")
        self.addr = addr
        self.cause = cause


def hex_addr(addr: int) -> str:
    """Address as sent by the host: 0x and eight uppercase digits (section 6.6)."""
    return f"0x{addr:08X}"


def number(text: str) -> int:
    """Decimal or 0x-prefixed hexadecimal integer of the command line."""
    try:
        return int(text, 0)
    except ValueError:
        raise argparse.ArgumentTypeError(f"{text!r} is not a decimal or 0x number") from None


def parse_args(argv: list | None = None) -> argparse.Namespace:
    """Options of the tool; a range outside the flash is a usage error."""
    parser = argparse.ArgumentParser(
        description=__doc__.split("\nVersion:")[0],  # Keep the version history out of --help
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("--addr", type=number, default=0, help="first address (default: 0x0)")
    parser.add_argument("--len", type=number, default=QSPI_FLASH_SIZE, dest="length",
                        help=f"bytes to read (default: 0x{QSPI_FLASH_SIZE:X}, the whole flash)")
    parser.add_argument("--out", type=Path,
                        help=f"binary output file (without it: hexdump, {QSPI_DUMP_MAX} bytes at most)")
    parser.add_argument("--format", choices=("bin", "hex"),
                        help="output format (default: hex for a .hex file, otherwise bin)")
    parser.add_argument("--base", type=number, default=0,
                        help="added to the flash addresses in an Intel HEX file (default: 0x0)")
    parser.add_argument("--port", help="serial port (default: serial.port in the bench configuration)")
    parser.add_argument("--bench-config", type=Path, default=DEFAULT_CONFIG, help="bench configuration file")
    args = parser.parse_args(argv)
    if not 0 <= args.addr < QSPI_FLASH_SIZE:
        parser.error(f"--addr must be between 0x0 and 0x{QSPI_FLASH_SIZE - 1:X}")
    if not 1 <= args.length <= QSPI_FLASH_SIZE - args.addr:
        parser.error(f"--len must be between 1 and 0x{QSPI_FLASH_SIZE - args.addr:X} (end of the flash)")
    if args.out is None and args.length > QSPI_DUMP_MAX:
        parser.error(f"--len over {QSPI_DUMP_MAX} needs --out")
    if args.out is None and (args.format is not None or args.base):
        parser.error("--format and --base need --out")
    if args.format is None and args.out is not None:
        args.format = "hex" if args.out.suffix.lower() == ".hex" else "bin"
    if not 0 <= args.base <= ADDRESS_LIMIT - args.addr - args.length:
        parser.error("--base puts the dump past 0xFFFFFFFF")
    return args


def load_bench_config(path: Path) -> dict:
    """Load bench.yaml; a missing key is a configuration error (KeyError or ValueError)."""
    with Path(path).open(encoding="utf-8") as stream:
        config = yaml.safe_load(stream)
    if not isinstance(config, dict) or config.get("schema_version") != SUPPORTED_SCHEMA:
        raise ValueError(f"schema_version must be {SUPPORTED_SCHEMA}")
    for section, keys in {
        "serial": ("port", "baudrate", "bytesize", "parity", "stopbits", "flow_control"),
        "timeouts": ("startup", "response", "make"),
        "delays": ("port_open_settle",),
        "hardware": ("board", "firmware_target", "reset_target"),
    }.items():
        missing = [key for key in keys if key not in config.get(section, {})]
        if missing:
            raise ValueError(f"missing {section}.{', '.join(missing)}")
    return config


def check_dump(response, addr: int, n: int) -> bytes:
    """The n bytes from addr of a QSPI_DUMP answer, checked against section 6.27."""
    if not response.ok:
        raise FunctionalError(f"QSPI_DUMP addr={hex_addr(addr)} len={n} answered status=ERR code={response.code}")
    lines = -(-n // QSPI_DUMP_LINE)
    if len(response.data) != lines:
        raise DumpMismatch(f"{len(response.data)} DATA records for len={n}, {lines} expected")
    data = b""
    for index, record in enumerate(response.data):
        line_addr = hex_addr(addr + index * QSPI_DUMP_LINE)
        if set(record) != {"addr", "data"}:
            raise DumpMismatch(f"DATA {index} has fields {sorted(record)}, addr and data expected")
        if record["addr"] != line_addr:
            raise DumpMismatch(f"DATA {index} addr={record['addr']}, {line_addr} expected")
        try:
            chunk = bytes.fromhex(record["data"])
        except ValueError:
            raise DumpMismatch(f"DATA {index} data is not hexadecimal") from None
        if record["data"] != record["data"].upper():
            raise DumpMismatch(f"DATA {index} data is not uppercase")
        size = min(QSPI_DUMP_LINE, n - index * QSPI_DUMP_LINE)
        if len(chunk) != size:
            raise DumpMismatch(f"DATA {index} holds {len(chunk)} bytes, {size} expected")
        data += chunk
    expected = {"len": str(n), "crc32": hex_addr(zlib.crc32(data))}
    if response.fields != expected:
        raise DumpMismatch(f"RESULT fields {response.fields}, {expected} expected")
    return data


def dump(board, addr: int, length: int, out, progress=None) -> int:
    """Write length bytes from addr to out in checked QSPI_DUMP blocks; return their CRC-32.

    progress(done, length) is called after each block. A failing block raises
    DumpFailed with its address: out then holds every byte before it.
    """
    board.require("QSPI_DUMP")
    crc = 0
    done = 0
    while done < length:
        start = addr + done
        n = min(QSPI_DUMP_MAX, length - done)
        try:
            data = check_dump(board.request("QSPI_DUMP", addr=hex_addr(start), len=n), start, n)
        except HilOutcome as error:
            raise DumpFailed(start, error) from None
        out.write(data)
        crc = zlib.crc32(data, crc)
        done += n
        if progress is not None:
            progress(done, length)
    return crc


def ihex_record(record_type: int, offset: int, data: bytes = b"") -> bytes:
    """One Intel HEX record with its checksum, uppercase, ended by CRLF."""
    body = bytes([len(data), offset >> 8, offset & 0xFF, record_type]) + data
    return f":{body.hex().upper()}{-sum(body) & 0xFF:02X}\r\n".encode("ascii")


class IntelHexWriter:
    """Binary stream turned into Intel HEX records from addr on; close() ends the file."""

    def __init__(self, stream, addr: int):
        self.stream = stream
        self.addr = addr  # Address of the next byte
        self.segment = None  # Upper 16 bits of the last extended linear address record

    def write(self, data: bytes) -> None:
        start = 0
        while start < len(data):
            segment, offset = divmod(self.addr, IHEX_SEGMENT)
            if segment != self.segment:
                self.stream.write(ihex_record(0x04, 0, segment.to_bytes(2, "big")))
                self.segment = segment
            n = min(IHEX_DATA_MAX, len(data) - start, IHEX_SEGMENT - offset)  # A record stays in its segment
            self.stream.write(ihex_record(0x00, offset, data[start:start + n]))
            self.addr += n
            start += n

    def close(self) -> None:
        if not self.stream.closed:
            self.stream.write(ihex_record(0x01, 0))
            self.stream.close()

    def __enter__(self):
        return self

    def __exit__(self, *exc) -> None:
        self.close()  # Also after a failure: the file then ends after the checked bytes


def hexdump(addr: int, data: bytes) -> str:
    """Lines of address, hex bytes and printable characters."""
    lines = []
    for offset in range(0, len(data), HEXDUMP_WIDTH):
        row = data[offset:offset + HEXDUMP_WIDTH]
        text = "".join(chr(byte) if 0x20 <= byte <= 0x7E else "." for byte in row)
        lines.append(f"{hex_addr(addr + offset)}  {row.hex(' ').upper():<{3 * HEXDUMP_WIDTH - 1}}  {text}")
    return "\n".join(lines)


class Progress:
    """Bytes read, percentage and time left, on one stderr line when it is a terminal."""

    def __init__(self, stream=sys.stderr):
        self.stream = stream
        self.started = time.monotonic()
        self.live = stream.isatty()

    def __call__(self, done: int, length: int) -> None:
        if not self.live:
            return
        elapsed = time.monotonic() - self.started
        left = elapsed * (length - done) / done
        self.stream.write(f"\r{done}/{length} bytes {100 * done / length:5.1f} %  {left:6.0f} s left ")
        self.stream.flush()
        if done == length:
            self.stream.write("\n")


def open_board(config: dict, port: str | None) -> tuple:
    """Open the port, then reset the board and identify it; return (adapter, board)."""
    hardware = config["hardware"]
    timeouts = config["timeouts"]
    settle = config["delays"]["port_open_settle"]
    programmer = Programmer(REPO_ROOT, hardware["board"], hardware["firmware_target"], hardware["reset_target"],
                            timeouts["make"])
    adapter = SerialAdapter.open(config["serial"], timeouts["response"], port)
    try:
        time.sleep(settle)  # Let the serial adapter settle after opening
        board = Board(adapter, programmer, timeouts["startup"], settle)  # No expected build: no build check
        board.start_session()
        board.identify()
        board.capabilities()
        board.require("QSPI_DUMP")  # A 1.x hil-bench lacks it: flash the current one
    except BaseException:
        adapter.close()
        raise
    return adapter, board


def main(argv: list | None = None) -> int:
    args = parse_args(argv)
    try:
        config = load_bench_config(args.bench_config)
    except (OSError, ValueError, yaml.YAMLError) as error:
        print(f"Configuration error in {args.bench_config}: {error}", file=sys.stderr)
        return EXIT_USAGE
    try:
        out = io.BytesIO() if args.out is None else args.out.open("wb")  # Before the reset: a bad path costs none
        if args.format == "hex":
            out = IntelHexWriter(out, args.base + args.addr)
    except OSError as error:
        print(f"Output error: {error}", file=sys.stderr)
        return EXIT_USAGE

    try:
        adapter, board = open_board(config, args.port)
    except (PortBusy, HilOutcome, OSError) as error:  # serial.SerialException derives from OSError
        out.close()
        print(f"Bench error: {error}", file=sys.stderr)
        return EXIT_BENCH

    started = time.monotonic()
    try:
        with adapter, out:
            crc = dump(board, args.addr, args.length, out, None if args.out is None else Progress())
            if args.out is None:
                print(hexdump(args.addr, out.getvalue()))  # Before the with closes the buffer
    except DumpFailed as error:
        end = args.addr + args.length
        print(f"\nDump stopped: {error}", file=sys.stderr)
        if args.out is not None:
            print(f"{args.out} holds the {error.addr - args.addr} bytes before 0x{error.addr:08X}", file=sys.stderr)
        print(f"Resume with: --addr 0x{error.addr:08X} --len {end - error.addr}", file=sys.stderr)
        return EXIT_DUMP if isinstance(error.cause, FunctionalError) else EXIT_BENCH
    except (HilOutcome, OSError) as error:  # Before the first block, the port, or the output file
        print(f"\nError: {error}", file=sys.stderr)
        return EXIT_BENCH

    elapsed = time.monotonic() - started
    print(f"{args.length} bytes from 0x{args.addr:08X} in {elapsed:.1f} s, crc32=0x{crc:08X}", file=sys.stderr)
    return EXIT_OK


if __name__ == "__main__":
    raise SystemExit(main())
