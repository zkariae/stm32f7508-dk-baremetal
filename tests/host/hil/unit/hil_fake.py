"""Fake serial port and fake firmware for the host tests of adapters/, without a board.

FakePort has the pyserial methods SerialAdapter uses. Each write() is kept
(with the baud rate it was sent at) and handed, without its terminator, to a
responder: a function that plays the firmware and returns the bytes of its
answer, which read_until() then gives back. firmware() is the responder of a
conforming hil-bench firmware; a test passes its own responder to make the
firmware misbehave. Given QSPI_DUMP in its commands, firmware() also answers
it from a fake flash whose bytes flash_bytes() gives (protocol.md section
6.27): DATA records of 32 bytes, then len and the CRC-32 of zlib.

Version: 1.2
Date: 01/12/2026
Author: Z. BEN-AKKA
History:
  1.0  27/10/2026  Initial version.
  1.1  01/12/2026  HELLO of a protocol 2.0 firmware.
  1.2  01/12/2026  QSPI_DUMP on a fake flash (protocol 2.0, section 6.27).
"""

import re
import time
import zlib

READ_WAIT_MAX = 0.05  # Seconds read_until() waits, like a timeout, when no line is complete
FLASH_SIZE = 0x01000000  # 16 MB, protocol.md section 6.6
DUMP_MAX = 4096  # Bytes per QSPI_DUMP, section 6.27
DUMP_LINE = 32  # Bytes per DATA record but the last
ADDR_RE = re.compile(r"0x[0-9A-Fa-f]{1,8}")
LEN_RE = re.compile(r"[1-9][0-9]*")


def flash_bytes(addr: int, length: int) -> bytes:
    """Content of the fake flash: a byte that depends on its address."""
    return bytes(((a * 7) ^ (a >> 8) ^ (a >> 16)) & 0xFF for a in range(addr, addr + length))


class FakePort:
    """pyserial-like port: write() hands each line to a responder, which queues reply bytes."""

    def __init__(self, responder=None):
        self.responder = responder or (lambda line: b"")
        self.incoming = bytearray()  # Bytes the firmware sent, not read yet
        self.written = []  # Each write, decoded, without its terminator
        self.writes = []  # (baudrate, bytes) of each write
        self.timeout = 1.0
        self.baudrate = 115200

    def write(self, data: bytes) -> int:
        self.writes.append((self.baudrate, bytes(data)))
        line = bytes(data).decode("latin-1").rstrip("\r\n")
        self.written.append(line)
        self.incoming += self.responder(line)
        return len(data)

    def flush(self) -> None:
        pass

    def reset_input_buffer(self) -> None:
        self.incoming.clear()

    def read_until(self, expected: bytes = b"\n") -> bytes:
        end = self.incoming.find(expected)
        if end < 0:
            time.sleep(min(self.timeout or 0, READ_WAIT_MAX))  # Nothing complete yet: wait like a timeout
            data, self.incoming[:] = bytes(self.incoming), b""
            return data
        data = bytes(self.incoming[: end + 1])
        del self.incoming[: end + 1]
        return data

    def close(self) -> None:
        pass


def dump_records(request_id: str, args: dict) -> list:
    """Records of QSPI_DUMP (section 6.27): DATA lines then RESULT, or RESULT alone if rejected."""
    addr_text, len_text = args.get("addr", ""), args.get("len", "")
    if set(args) != {"addr", "len"} or not ADDR_RE.fullmatch(addr_text) or not LEN_RE.fullmatch(len_text):
        return [f"RESULT id={request_id} status=ERR code=INVALID_ARGUMENT"]
    addr, length = int(addr_text, 16), int(len_text)
    if length > DUMP_MAX or addr + length > FLASH_SIZE:
        return [f"RESULT id={request_id} status=ERR code=INVALID_ARGUMENT"]
    data = flash_bytes(addr, length)
    records = [f"DATA id={request_id} addr=0x{addr + start:08X} data={data[start:start + DUMP_LINE].hex().upper()}"
               for start in range(0, length, DUMP_LINE)]
    return records + [f"RESULT id={request_id} status=OK len={length} crc32=0x{zlib.crc32(data):08X}"]


def firmware(build: str = "abc1234", commands: tuple = ("HELLO", "CAPS")):
    """Responder of a conforming hil-bench firmware for HELLO, CAPS and, if listed, QSPI_DUMP."""

    def respond(line: str) -> bytes:
        tokens = line.split()
        request_id = tokens[1].split("=")[1]
        command = tokens[2].split("=")[1]
        if command == "HELLO":
            records = [f"RESULT id={request_id} status=OK name=hil-bench proto=2.0 fw=2.0.0 build={build}"]
        elif command == "CAPS":
            records = [f"RESULT id={request_id} status=OK total={len(commands)} start=0 names={','.join(commands)}"]
        elif command == "QSPI_DUMP" and command in commands:
            records = dump_records(request_id, dict(token.split("=", 1) for token in tokens[3:]))
        else:
            records = [f"RESULT id={request_id} status=ERR code=UNKNOWN_COMMAND"]
        return "".join(f"{record}\r\n" for record in records + [f"END id={request_id}"]).encode()

    return respond
