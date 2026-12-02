<!-- SPDX-License-Identifier: MIT -->
<!--
****************************
\file       tests/protocol.md
\brief      HIL firmware-to-host protocol specification.

\author     Z. BEN-AKKA
\version    1.18
\date       02/12/2026

\details
  Specifies the HIL host-firmware serial interface, including record syntax,
  version compatibility, multi-line responses (DATA records), HELLO, CAPS,
  LED, QSPI, GPIO, LCD and touch commands, reset reporting, error handling,
  transaction timeouts, and session recovery. The document revision is
  independent of the wire protocol and firmware versions.

\section protocol_md_version_history Version history
| Version | Date       | Author      | Description                              |
|:-------:|:----------:|:------------|:-----------------------------------------|
| 1.0     | 14/10/2026 | Z. BEN-AKKA | Initial version.                         |
| 1.1     | 16/10/2026 | Z. BEN-AKKA | Formalize HIL records, commands, reset reporting, and recovery. |
| 1.2     | 22/10/2026 | Z. BEN-AKKA | Update §2.4 note: the UART driver now receives. |
| 1.3     | 22/10/2026 | Z. BEN-AKKA | Add noise and RX overflow to BAD_FRAME; report line errors once at the terminator. |
| 1.4     | 27/10/2026 | Z. BEN-AKKA | Specify LED_SET and LED_GET; protocol 1.1. |
| 1.5     | 28/10/2026 | Z. BEN-AKKA | Specify QSPI_ID, QSPI_READ, QSPI_ERASE and QSPI_WRITE; protocol 1.2. |
| 1.6     | 28/10/2026 | Z. BEN-AKKA | Limit QSPI data to 32 bytes: lines are 128 bytes at most. |
| 1.7     | 28/10/2026 | Z. BEN-AKKA | QSPI_ID result field jedec_id: id is a reserved key. |
| 1.8     | 28/10/2026 | Z. BEN-AKKA | QSPI: page rule and test area layout (section 6.6). |
| 1.9     | 29/10/2026 | Z. BEN-AKKA | Specify GPIO_CONFIG and the LCD commands; protocol 1.3. |
| 1.10    | 19/11/2026 | Z. BEN-AKKA | Specify TOUCH_ID and TOUCH_READ; protocol 1.4. |
| 1.11    | 20/11/2026 | Z. BEN-AKKA | Touch: a count above 5 means no touch, not DEVICE_ERROR (section 6.20). |
| 1.12    | 20/11/2026 | Z. BEN-AKKA | Specify LCD_CIRCLE (section 6.23); protocol 1.4. |
| 1.13    | 20/11/2026 | Z. BEN-AKKA | Specify LCD_LINE (section 6.24); protocol 1.4. |
| 1.14    | 25/11/2026 | Z. BEN-AKKA | Specify LCD_TEXT (section 6.25); protocol 1.5. |
| 1.15    | 26/11/2026 | Z. BEN-AKKA | Specify TOUCH_DRAW (section 6.26); protocol 1.6. |
| 1.16    | 26/11/2026 | Z. BEN-AKKA | TOUCH_DRAW is a drawing mode, started and stopped (section 6.26); protocol 1.6. |
| 1.17    | 30/11/2026 | Z. BEN-AKKA | Specify the DATA record and QSPI_DUMP (section 6.27); protocol 2.0. |
| 1.18    | 02/12/2026 | Z. BEN-AKKA | Font header paths in the board submodule (section 6.25); protocol unchanged. |
****************************
-->

# HIL host–firmware protocol specification

## 1. Scope

This specification defines the serial interface between the PC test host and
the STM32F7508-DK HIL bench firmware. It specifies:

- the serial transport parameters and line framing;
- session establishment and version compatibility;
- the request and response records;
- the result and error codes;
- the reporting of the board reset cause;
- timeouts and recovery.


The command set of protocol 2.0 contains `HELLO`, `CAPS`, `LED_SET`,
`LED_GET`, `QSPI_ID`, `QSPI_READ`, `QSPI_ERASE`, `QSPI_WRITE`, `QSPI_DUMP`, `GPIO_CONFIG`,
`LCD_INIT`, `LCD_CLOCK`, `LCD_TIMING`, `LCD_LAYER`, `LCD_SCAN`, `LCD_FILL`,
`LCD_PIXEL`, `LCD_CIRCLE`, `LCD_LINE`, `LCD_TEXT`, `TOUCH_ID`, `TOUCH_READ`
and `TOUCH_DRAW`. Additional commands SHALL be specified in section 6 before either
endpoint implements them.

### 1.1 Conventions

The key words **SHALL**, **SHALL NOT**, **SHOULD**, **SHOULD NOT**, and
**MAY** in this document are to be interpreted as described in RFC 2119 and
RFC 8174 when, and only when, they appear in all capitals:

- **SHALL** / **SHALL NOT**: absolute requirement or prohibition.
- **SHOULD** / **SHOULD NOT**: recommendation; a deviation requires a
  documented reason.
- **MAY**: optional behavior.

### 1.2 Terms

| Term         | Definition                                                                               |
|:-------------|:-----------------------------------------------------------------------------------------|
| Host         | The PC test runner that drives the protocol.                                             |
| Firmware     | The program running on the STM32F7508-DK that answers requests.                          |
| Record       | One line of text sent over the link, terminated as defined in section 2.2.               |
| Session      | The exchange that starts with a valid readiness banner and ends at the next board reset. |
| Transaction  | One request and its correlated response records.                                         |

Examples and notes are informative. All other text is normative.

## 2. Transport

### 2.1 Serial link

Both endpoints SHALL use the following link parameters:

| Parameter | Value |
|:--|:--|
| Interface | ST-LINK virtual COM port, connected to the board's USART1 |
| Baud rate | 115200 bit/s |
| Data format | 8 data bits, no parity, 1 stop bit (8N1) |
| Flow control | None |

### 2.2 Line framing

- Each record SHALL be sent as one line terminated by CRLF (`\r\n`).
- On reception, each endpoint SHALL also accept LF (`\n`) alone as a line
  terminator and SHALL remove one CR immediately preceding the LF.
- A line SHALL contain only printable ASCII characters (0x20 to 0x7E),
  excluding the terminator.
- A line SHALL NOT exceed 128 bytes, excluding the terminator. This limit
  applies in both directions.
- A received line that is empty or contains only spaces SHALL be ignored.

### 2.3 Record syntax

Each record SHALL have the following form:

```text
<TYPE> [<key>=<value> ...]
```

- `<TYPE>` SHALL consist of uppercase letters (`A` to `Z`).
- `<key>` SHALL consist of lowercase letters, digits, and underscores
  (`a` to `z`, `0` to `9`, `_`), and SHALL start with a letter.
- `<value>` SHALL be a non-empty sequence of printable ASCII characters
  excluding space (0x20) and `=` (0x3D). Values are case-sensitive.
- An endpoint SHALL send exactly one space (0x20) between tokens and SHALL
  NOT send leading or trailing spaces. On reception, an endpoint SHALL
  accept one or more spaces between tokens and SHALL ignore leading and
  trailing spaces.
- Protocol version 2.x does not support quoting, escape sequences, or binary
  payloads; bytes are sent in hexadecimal (see section 6.6).

Only records defined by this specification SHALL be sent on the protocol
link. Debug or other non-protocol output SHALL NOT be sent on it.

### 2.4 Line errors

- If a received line exceeds the maximum length, the firmware SHALL discard
  all bytes up to and including the next terminator. It SHALL then send
  `ERROR code=LINE_TOO_LONG` once.
- If a received line contains a byte outside 0x20 to 0x7E, or a UART framing,
  noise or overrun error or a receive-buffer overflow occurs while it is being
  received, the firmware SHALL discard all bytes up to and including the next
  terminator. It SHALL then send `ERROR code=BAD_FRAME` once.
- If a line both exceeds the maximum length and contains such an error, the
  firmware SHALL send `ERROR code=LINE_TOO_LONG` only (see section 5.2.2).
- If the host receives a line from the firmware that violates sections 2.2 or
  2.3, it SHALL treat it as a protocol failure, except during startup (see
  section 4.1).

> **Note (informative):** A CR that is not immediately followed by LF is a
> byte outside 0x20 to 0x7E. An error that occurs between two lines belongs to
> the next line, which is then reported as `BAD_FRAME` when its terminator is
> received.

## 3. Versioning and compatibility

### 3.1 Version identifiers

This document uses three independent version identifiers:

| Identifier | Location | Purpose |
|:--|:--|:--|
| Document revision | `\version` in the file header | Tracks editorial and normative changes to this document. |
| Protocol version | `proto` field of the readiness banner | Identifies the wire protocol implemented by the firmware. |
| Firmware version | `fw` field of the readiness banner | Identifies the firmware image. |

This revision of the document specifies protocol version **2.0**. A document
revision MAY change without changing the protocol version, for example to
clarify wording.

The firmware version SHALL NOT be used to determine protocol compatibility.
The commands supported by a firmware image are reported by the `CAPS`
command (see section 6.3).

### 3.2 Protocol version format

The protocol version SHALL have the form `<major>.<minor>`, where `<major>`
and `<minor>` are unsigned decimal integers without leading zeros.

The major version SHALL be incremented for any change that is not backward
compatible, including:

- removing a command, argument, or result field;
- changing the syntax or meaning of an existing record, field, or value;
- adding a new record type.

The minor version SHALL be incremented, and the major version kept, for any
backward-compatible addition, limited to:

- a new command;
- a new optional argument for an existing command;
- a new result field;
- a new error code.

> **Note (informative):** Protocol 2.0 differs from protocol 1.6 only by the
> `DATA` record (see section 5.2.1), a new record type, and by the
> `QSPI_DUMP` command that sends it (see section 6.27).

### 3.3 Compatibility rules

For minor additions to remain compatible, both endpoints SHALL follow these
rules:

- The host SHALL ignore result fields that it does not recognize.
- The host SHALL treat an error code that it does not recognize as a
  firmware-reported functional error.
- The firmware SHALL reject an argument that it does not recognize with
  `status=ERR code=INVALID_ARGUMENT`.

### 3.4 Host compatibility check

After receiving the readiness banner and before sending any request, the host
SHALL check the `proto` field:

- If the field is missing or malformed, the host SHALL treat the session as a
  startup failure.
- If the major version differs from the major version supported by the host,
  the host SHALL NOT send any request and SHALL report the session as
  `INCOMPATIBLE_PROTOCOL`.
- If the major versions match, the host SHALL proceed, regardless of the minor
  version.

`HELLO` and `CAPS` are mandatory in every firmware and MAY be sent without
prior capability discovery. Before sending any other command in a session,
the host SHALL obtain the complete list of supported commands with `CAPS`
(see section 6.3).

The host SHALL NOT send a command that is not in the list returned by
`CAPS`. A test case that requires a command that is not in this list SHALL
be reported as `UNSUPPORTED_COMMAND`.

`INCOMPATIBLE_PROTOCOL` and `UNSUPPORTED_COMMAND` are host-side report
outcomes. They are never sent on the protocol link.

## 4. Session establishment and reset reporting

### 4.1 Readiness banner

After reset-cause capture (see section 4.2) and firmware initialization, the
firmware SHALL send exactly one readiness banner per boot:

```text
READY name=hil-bench fw=1.0.0 proto=1.0 build=3f2a9c1 reset=IWDG reset_flags=0x24000000
```

The banner SHALL contain the following fields, in this order:

| Field | Definition | Format | Max. value length |
|:--|:--|:--|:--|
| `name` | Firmware identifier. | Lowercase letters, digits, and `-`. | 16 |
| `fw` | Firmware image version. | `<major>.<minor>.<patch>`, unsigned decimal integers. | 16 |
| `proto` | Protocol version (see section 3.2). | `<major>.<minor>` | 7 |
| `build` | Abbreviated source revision. | 7 to 12 lowercase hexadecimal characters, optionally followed by `-dirty`; or `unknown`. | 18 |
| `reset` | Decoded reset cause (see section 4.2). | One token from the table in section 4.2, or unknown | 7 |
| `reset_flags` | Raw `RCC_CSR` reset flags, bits 31:25, masked with `0xFE000000`. | `0x` followed by 8 uppercase hexadecimal digits. | 10 |

With these limits, the banner does not exceed 123 bytes, within the
maximum line length of section 2.2.

The host SHALL ignore banner fields that it does not recognize. A valid
readiness banner is a `READY` record that conforms to section 2.3 and
contains all the fields above with values in the specified formats.

Before releasing the board from reset, the host SHALL flush its serial
receive buffer. It SHALL then wait for a valid readiness banner within the
startup timeout (see section 8.1). While waiting, the host SHALL ignore any
line that is not a valid readiness banner. If no valid readiness banner is
received within the startup timeout, the host SHALL report
`STARTUP_FAILURE`.

The firmware SHALL discard any byte received before it has sent the
readiness banner.

### 4.2 Reset-cause capture

At the earliest firmware startup point, before clearing reset flags or running
application initialization, the firmware SHALL read `RCC_CSR` and save the reset
cause bits. It SHALL then clear the flags by setting `RMVF` after saving the
snapshot. The firmware SHALL report the masked snapshot in `reset_flags`.

| RCC_CSR flag | `reset` token | Meaning |
|:--|:--|:--|
| `LPWRRSTF` | `LPWR` | Low-power reset |
| `WWDGRSTF` | `WWDG` | Window watchdog reset |
| `IWDGRSTF` | `IWDG` | Independent watchdog reset |
| `SFTRSTF` | `SW` | Software reset |
| `PINRSTF` | `PIN` | Reset through NRST pin |
| `PORRSTF` | `POR` | POR/PDR reset |
| `BORRSTF` | `BOR` | Brownout reset  |

`reset` SHALL contain exactly one token, selected as the first flag set in
the following priority order:

`LPWR`, `WWDG`, `IWDG`, `SW`, `POR`, `BOR`, `PIN`.

If no recognized flag is set, `reset` SHALL be `unknown`. `reset_flags`
SHALL always contain the raw masked flags, so that all set flags remain
available to the host.

> **Note (informative):** Internal resets (watchdog, software, low-power)
> drive the NRST pin, so `PINRSTF` is normally set together with the flag of
> the actual cause. A POR/PDR also sets `BORRSTF`. The priority order reports
> the actual cause in these cases. RCC reset flags identify the reset
> mechanism; they do not identify a preceding HardFault.

### 4.3 Unexpected reset during a session

The host SHALL accept a `READY` record only while in the startup or explicit
recovery state. Receipt of any `READY` record in the active session SHALL be
reported as `UNEXPECTED_RESET`. The host MUST fail the current
transaction, if any, fail the session, record the banner's reset fields, and
MUST NOT treat the banner as a new session. A new session requires an explicit
host reset and a new startup phase.

## 5. Requests and responses

### 5.1 Request
The host SHALL send each request as a single line with this format:

```text
CMD id=<id> command=<command> [<key>=<value> ...]
```

- `CMD` SHALL be the first token, followed by `id` and then `command`, in that
  order. Command arguments, if any, SHALL follow `command`.
- `<id>` SHALL be an unsigned decimal integer in the range 1 to 65535, written
  without a sign or leading zeros.
- `<command>` SHALL be `HELLO`, `CAPS`, or a command name returned by
  `CAPS` in the current session (see section 6.3).
- `id` and `command` are reserved keys and SHALL NOT be used as argument keys.
  Each argument key SHALL appear at most once in a request.

The host SHALL NOT send a new request until it has received the `END` record
of the previous request, or until that request has timed out (see section 8.1).

Within a session, the host SHALL use ID 1 for the first request and SHALL
increment the ID by exactly 1 for each subsequent request. An ID SHALL NOT be
reused within a session. After sending the request with ID 65535, the host
SHALL reset the board and wait for a new readiness banner before sending
another request. The next session starts again at ID 1.

### 5.2 Response

#### 5.2.1 Correlated response

For each request whose `id` field is present and valid (see section 5.1), the
firmware SHALL send exactly one `RESULT` record followed by exactly one `END`
record. Both records SHALL carry the request ID unchanged.

On success:

```text
RESULT id=<id> status=OK [<key>=<value> ...]
END id=<id>
```

On failure:

```text
RESULT id=<id> status=ERR code=<error-code> [<key>=<value> ...]
END id=<id>
```

- `id` and `status` SHALL be the first two fields of `RESULT`, in that order.
  When `status=ERR`, `code` SHALL be the third field. When `status=OK`, the
  `code` field SHALL NOT be present.
- `status` SHALL be either `OK` or `ERR`.
- `id`, `status`, and `code` are reserved keys and SHALL NOT be used as result
  field keys. Each result field key SHALL appear at most once.
- `END` SHALL contain only the `id` field.
- A request with a valid ID whose other fields are invalid (for example, a
  missing `command`, a duplicate key, or an argument token without =) SHALL receive a
  correlated `RESULT` with `status=ERR code=BAD_REQUEST`.

Before `RESULT`, the firmware MAY send zero or more `DATA` records, only for
a command whose definition in section 6 specifies them:

```text
DATA id=<id> [<key>=<value> ...]
RESULT id=<id> status=OK [<key>=<value> ...]
END id=<id>
```

- `id` SHALL be the first field of `DATA` and SHALL carry the request ID
  unchanged.
- `id`, `status`, and `code` are reserved keys and SHALL NOT be used as data
  field keys. Each data field key SHALL appear at most once in a record.
- The firmware SHALL NOT send a `DATA` record after `RESULT`.
- A command whose definition does not specify `DATA` records SHALL NOT send
  any.
- `RESULT` MAY report `status=ERR` after `DATA` records, when the command
  fails after it has started to send them.

A `READY` record received while a transaction is outstanding SHALL be
handled as defined in section 4.3, not as a protocol failure.

The firmware SHALL NOT send any other record for a transaction after its
`END` record.

#### 5.2.2 Uncorrelated error

The firmware SHALL send an uncorrelated `ERROR` record, without `RESULT` or
`END`, in these cases:

| Condition | Record |
|:--|:--|
| The line exceeds the maximum length (see section 2.2). | `ERROR code=LINE_TOO_LONG` |
| The line does not start with `CMD`, or its `id` field is missing, not a decimal integer, or outside 1 to 65535. | `ERROR code=BAD_FRAME` |

The length check SHALL be applied before any other check. The firmware SHALL
discard the offending line and SHALL NOT execute any command from it.

#### 5.2.3 Host validation

The host SHALL consider a transaction complete only after it has received
zero or more valid `DATA` records, then a valid `RESULT` and then a valid
`END`, all carrying the ID of the outstanding request, before the response
timeout (see section 8.1). The host SHALL pass the `DATA` records to the test
in the order received.

The host SHALL classify the transaction as a protocol failure if any of the
following occurs while it is outstanding:

- a record with an ID other than the outstanding ID;
- a record that does not conform to this section;
- a second `RESULT`, or an `END` received before `RESULT`;
- a `DATA` record received after `RESULT`;
- an `ERROR` record;
- the response timeout expiring before `END` is received.

On a protocol failure, the host SHALL apply the recovery procedure of
section 8.3.

## 6. Command definition

### 6.1 Command specification rules

Each command SHALL be specified in this section with the following
information before either endpoint implements it:

| Item | Content |
|:--|:--|
| Arguments | Key, value format, and range of each argument; whether it is required or optional. |
| Success result | Key and value format of each result field. |
| Data records | Key and value format of each `DATA` field, and the number of records, if the command sends any (see section 5.2.1). |
| Error codes | The `code` values that the command can return, with their meaning for this command. |
| Timeout | Maximum time from the end of the request transmission to the reception of `END`. |
| Side effects | Hardware or firmware state changed by the command, if any. |

A complete response line SHALL NOT exceed the maximum line length defined in
section 2.2. The host SHALL NOT rely on the order of result fields after the
reserved fields defined in section 5.2.1.

A command name SHALL consist of 1 to 32 uppercase letters, digits, and
underscores, and SHALL start with a letter.

### 6.2 `HELLO`

`HELLO` checks the complete command path: firmware reception, parsing,
dispatch, and response. Every conforming firmware SHALL implement `HELLO` and SHALL include it in the
list returned by `CAPS`.

| Item | Specification |
|:--|:--|
| Arguments | None. |
| Success result | `name=<name> proto=<proto> fw=<fw> build=<build>` |
| Error codes | `INVALID_ARGUMENT` if any argument is present. `BAD_REQUEST` as defined in section 5.2.1. |
| Timeout | 2 s. |
| Side effects | None. `HELLO` MAY be sent any number of times in a session. |

Result fields:

| Field | Value |
|:--|:--|
| `name` | Firmware name. For the HIL bench firmware: `hil-bench`. |
| `proto` | Protocol version implemented by the firmware (see section 3.2). |
| `fw` | Firmware version. |
| `build` | Abbreviated source revision, in the format defined in section 4.1. |

The values of `name`, `proto`, `fw`, and `build` SHALL be identical to the
corresponding fields of the readiness banner sent at the start of the
session. The host SHALL treat any difference as a protocol failure.

If the host configuration provides the expected build identifier, the host
SHALL compare it with `build`. A different value, including `unknown`, SHALL
be reported as `BUILD_MISMATCH` unless the host configuration explicitly
accepts it. `BUILD_MISMATCH` is a host-side report outcome and is never sent
on the protocol link.

Example (informative):

```text
CMD id=1 command=HELLO
RESULT id=1 status=OK name=hil-bench proto=1.0 fw=1.0.0 build=3f2a9c1
END id=1
```

### 6.3 `CAPS`

`CAPS` returns the names of the commands supported by the firmware. Because a
response line is limited in length, the list is returned in pages. Every
conforming firmware SHALL implement `CAPS`.

| Item | Specification |
|:--|:--|
| Arguments | `start` (optional): zero-based index of the first name to return, unsigned decimal integer. Default: 0. |
| Success result | `total=<n> start=<i> names=<name>[,<name>...] [next=<j>]` |
| Error codes | `INVALID_ARGUMENT` if `start` is malformed or not lower than `total`, or if any other argument is present. `BAD_REQUEST` as defined in section 5.2.1. |
| Timeout | 2 s. |
| Side effects | None. |

Result fields:

| Field | Value |
|:--|:--|
| `total` | Total number of supported commands, from 2 to 255. |
| `start` | Index of the first name in `names`, equal to the requested `start`. |
| `names` | One or more command names, separated by commas, starting at index `start`. |
| `next` | Index of the next name to request. Present only if names remain after this page. |

Firmware requirements:

- The list SHALL include `HELLO` and `CAPS`, and SHALL NOT contain
  duplicates.
- The order of the list SHALL be fixed for a given firmware image.
- Each page SHALL contain as many complete names as fit within the maximum
  line length of section 2.2, and at least one name.

Host requirements:

- The host SHALL request pages starting with `start=0`, and then with
  `start` set to the received `next`, until a response has no `next` field.
- The host SHALL treat the following as a protocol failure: a `total` that
  changes between pages, a `start` that differs from the request, a
  duplicate name, a final count of names different from `total`, or a list
  without `HELLO` or `CAPS`.

Example (informative), with a single page, for a firmware with the eight
commands of protocol 1.2:

```text
CMD id=2 command=CAPS
RESULT id=2 status=OK total=8 start=0 names=HELLO,CAPS,LED_SET,LED_GET,QSPI_ID,QSPI_READ,QSPI_ERASE,QSPI_WRITE
END id=2
```

Example (informative), with three pages, for the twenty-three commands of
protocol 2.0. The second page stops before `LCD_FILL`: the room for
` next=15` must remain. The pages are the same for every request id, up to
`id=65535`; the third page is then 128 bytes long, the maximum of section
2.2:

```text
CMD id=2 command=CAPS
RESULT id=2 status=OK total=23 start=0 names=HELLO,CAPS,LED_SET,LED_GET,QSPI_ID,QSPI_READ,QSPI_ERASE,QSPI_WRITE next=8
END id=2
CMD id=3 command=CAPS start=8
RESULT id=3 status=OK total=23 start=8 names=QSPI_DUMP,GPIO_CONFIG,LCD_INIT,LCD_CLOCK,LCD_TIMING,LCD_LAYER,LCD_SCAN next=15
END id=3
CMD id=4 command=CAPS start=15
RESULT id=4 status=OK total=23 start=15 names=LCD_FILL,LCD_PIXEL,LCD_CIRCLE,LCD_LINE,LCD_TEXT,TOUCH_ID,TOUCH_READ,TOUCH_DRAW
END id=4
```

### 6.4 `LED_SET`

`LED_SET` drives the user LED LD1 of the board (pin PI1, lit when high) and
reports the level read back on the pin.

| Item | Specification |
|:--|:--|
| Arguments | `state` (required): `on`, `off` or `toggle`, in lowercase. |
| Success result | `state=<on\|off>` |
| Error codes | `INVALID_ARGUMENT` if `state` is missing or has another value, or if any other argument is present. `DEVICE_ERROR` if the level read back on the pin differs from the requested state. `BAD_REQUEST` as defined in section 5.2.1. |
| Timeout | 2 s. |
| Side effects | LD1 takes the requested state, or the opposite of its current state for `toggle`, and keeps it until the next `LED_SET` or a reset. |

Result fields:

| Field | Value |
|:--|:--|
| `state` | State of LD1 after the command, from the pin level in the GPIO input data register: `on` if lit, `off` otherwise. |

Firmware requirements:

- After any reset, the firmware SHALL turn LD1 off before sending the
  readiness banner.

Example (informative):

```text
CMD id=3 command=LED_SET state=on
RESULT id=3 status=OK state=on
END id=3
```

### 6.5 `LED_GET`

`LED_GET` reports the state of LD1 without changing it.

| Item | Specification |
|:--|:--|
| Arguments | None. |
| Success result | `state=<on\|off>`, as defined for `LED_SET` (section 6.4). |
| Error codes | `INVALID_ARGUMENT` if any argument is present. `BAD_REQUEST` as defined in section 5.2.1. |
| Timeout | 2 s. |
| Side effects | None. |

Example (informative):

```text
CMD id=4 command=LED_GET
RESULT id=4 status=OK state=on
END id=4
```

### 6.6 QSPI commands

`QSPI_ID`, `QSPI_READ`, `QSPI_ERASE`, `QSPI_WRITE` and `QSPI_DUMP` (section
6.27) access the 16 MB N25Q128A serial NOR flash of the board through the
QUADSPI interface in indirect mode [N4] [N5]. The following rules apply to
the five commands.

| Item | Rule |
|:--|:--|
| Address | `addr` is a byte offset in the flash, not an address of the memory-mapped region: `0x` followed by 1 to 8 hexadecimal digits. |
| Data | `data` is a sequence of 2 to 64 hexadecimal digits, an even number of them, two per byte; the first byte is at the lowest address. |
| Digit case | The firmware SHALL accept hexadecimal digits in uppercase or lowercase, and SHALL send them in uppercase. The prefix is always a lowercase `0x`. |
| Test area | The last 64 KB block of the flash, from `0x00FF0000` to `0x00FFFFFF`. The firmware SHALL reject any erase or write outside the test area; reads are allowed in the whole flash. |
| Page | The flash is programmed by 256-byte pages; each page starts at a multiple of `0x100`. The bytes of one `QSPI_WRITE` SHALL be within one page: `(addr mod 256) + n ≤ 256`, where n is the number of bytes. |

The test area protects the rest of the flash, which may hold an application
executed in place. The host SHALL NOT assume anything about the content of
the test area at the start of a session.

Test area layout (informative). Block and page numbers are relative to the
test area: block b starts at `0x00FF0000 + b × 0x1000` and page p at
`0x00FF0000 + p × 0x100`.

```text
Test area: 0x00FF0000 – 0x00FFFFFF (64 KB = 16 blocks = 256 pages)

Block 0   0x00FF0000 – 0x00FF0FFF   (4096 bytes, one QSPI_ERASE)
  Page 0    0x00FF0000 – 0x00FF00FF
  Page 1    0x00FF0100 – 0x00FF01FF
  ...
  Page 15   0x00FF0F00 – 0x00FF0FFF
Block 1   0x00FF1000 – 0x00FF1FFF
  Page 16   0x00FF1000 – 0x00FF10FF
  ...
Block 15  0x00FFF000 – 0x00FFFFFF
  ...
  Page 255  0x00FFFF00 – 0x00FFFFFF
```

A write that starts at a multiple of 32 never crosses a page, since it holds
32 bytes at most and 256 is a multiple of 32. The host writes longer data in
32-byte pieces at such addresses, or splits a write at the page boundary
(informative):

```text
CMD id=9 command=QSPI_WRITE addr=0x00FF00FE data=0102
CMD id=10 command=QSPI_WRITE addr=0x00FF0100 data=03
```

### 6.7 `QSPI_ID`

`QSPI_ID` reads the JEDEC identifier of the flash (instruction `0x9F`).

| Item | Specification |
|:--|:--|
| Arguments | None. |
| Success result | `jedec_id=0x<8 hexadecimal digits>` |
| Error codes | `INVALID_ARGUMENT` if any argument is present. `DEVICE_TIMEOUT` if the flash does not answer. `BAD_REQUEST` as defined in section 5.2.1. |
| Timeout | 2 s. |
| Side effects | None. |

Result fields:

| Field | Value |
|:--|:--|
| `jedec_id` | The three identifier bytes, the first byte received in bits 7:0: manufacturer [I4], memory type, then capacity. For the N25Q128A: `0x0018BA20`. |

Example (informative):

```text
CMD id=5 command=QSPI_ID
RESULT id=5 status=OK jedec_id=0x0018BA20
END id=5
```

### 6.8 `QSPI_READ`

`QSPI_READ` reads bytes from the flash.

| Item | Specification |
|:--|:--|
| Arguments | `addr` (required): first byte, as defined in section 6.6. `len` (required): number of bytes, unsigned decimal integer from 1 to 32. |
| Success result | `data=<2 × len hexadecimal digits>` |
| Error codes | `INVALID_ARGUMENT` if an argument is missing, malformed or out of range, if `addr + len` exceeds `0x01000000`, or if any other argument is present. `DEVICE_TIMEOUT` if the flash does not answer. `BAD_REQUEST` as defined in section 5.2.1. |
| Timeout | 2 s. |
| Side effects | None. |

Result fields:

| Field | Value |
|:--|:--|
| `data` | The `len` bytes read from `addr`, as defined in section 6.6. |

Example (informative):

```text
CMD id=6 command=QSPI_READ addr=0x00FF0000 len=4
RESULT id=6 status=OK data=FFFFFFFF
END id=6
```

### 6.9 `QSPI_ERASE`

`QSPI_ERASE` erases one 4 KB block of the test area (instruction `0x20`).

| Item | Specification |
|:--|:--|
| Arguments | `addr` (required): first byte of the block, as defined in section 6.6, a multiple of 4096 within the test area. |
| Success result | No result field. |
| Error codes | `INVALID_ARGUMENT` if `addr` is missing, malformed, not a multiple of 4096 or outside the test area, or if any other argument is present. `DEVICE_TIMEOUT` if the erase does not end within the firmware's internal time limit. `BAD_REQUEST` as defined in section 5.2.1. |
| Timeout | 2 s. |
| Side effects | The 4096 bytes of the block read `0xFF`. |

Firmware requirements:

- The internal time limit of the erase SHALL cover the maximum 4 KB erase
  time of the flash [N5] and SHALL leave enough time to send `END` within the
  timeout. The HIL bench firmware uses 1 s.

Example (informative):

```text
CMD id=7 command=QSPI_ERASE addr=0x00FF0000
RESULT id=7 status=OK
END id=7
```

### 6.10 `QSPI_WRITE`

`QSPI_WRITE` programs bytes of the test area (instruction `0x02`).

| Item | Specification |
|:--|:--|
| Arguments | `addr` (required): first byte, as defined in section 6.6. `data` (required): 1 to 32 bytes, as defined in section 6.6. |
| Success result | No result field. |
| Error codes | `INVALID_ARGUMENT` if an argument is missing or malformed, if the bytes are not all within the test area, if they cross a 256-byte page boundary (section 6.6), or if any other argument is present. `DEVICE_TIMEOUT` if the program does not end within the firmware's internal time limit. `BAD_REQUEST` as defined in section 5.2.1. |
| Timeout | 2 s. |
| Side effects | Each byte becomes the bitwise AND of its previous value and the written value: programming only changes bits from 1 to 0. |

Firmware requirements:

- The internal time limit of the program SHALL cover the maximum page program
  time of the flash [N5] and SHALL leave enough time to send `END` within the
  timeout. The HIL bench firmware uses 100 ms.
- The firmware does not read the bytes back. The host SHALL use `QSPI_READ` to
  check the result.

Example (informative):

```text
CMD id=8 command=QSPI_WRITE addr=0x00FF0000 data=0123ABCD
RESULT id=8 status=OK
END id=8
```

### 6.11 `GPIO_CONFIG`

`GPIO_CONFIG` reports the configuration and the input level of one GPIO pin,
without changing it [N4]. The host compares the result with the pin
assignment of the datasheet [N6], not with a table of the firmware.

| Item | Specification |
|:--|:--|
| Arguments | `port` (required): one uppercase letter from `A` to `K`. `pin` (required): unsigned decimal integer from 0 to 15, without leading zeros. |
| Success result | `mode=<input\|output\|af\|analog> af=<0..15> level=<0\|1>` |
| Error codes | `INVALID_ARGUMENT` if an argument is missing, malformed or out of range, or if any other argument is present. `BAD_REQUEST` as defined in section 5.2.1. |
| Timeout | 2 s. |
| Side effects | The clock of the port is enabled if it was not. The configuration and the output of the pin are unchanged. |

Result fields:

| Field | Value |
|:--|:--|
| `mode` | Pin mode, from `GPIOx_MODER`: `input`, `output`, `af` (alternate function) or `analog`. |
| `af` | Alternate function number, from `GPIOx_AFRL` or `GPIOx_AFRH`, unsigned decimal integer. Reported in every mode. |
| `level` | Pin level, from `GPIOx_IDR`: `1` if high, `0` if low. |

`GPIO_CONFIG` MAY be sent at any time in a session; it does not require
`LCD_INIT`.

Example (informative), pin PG12 (LTDC_B4) after `LCD_INIT`:

```text
CMD id=9 command=GPIO_CONFIG port=G pin=12
RESULT id=9 status=OK mode=af af=9 level=0
END id=9
```

### 6.12 LCD commands

`LCD_INIT`, `LCD_CLOCK`, `LCD_TIMING`, `LCD_LAYER`, `LCD_SCAN`, `LCD_FILL`,
`LCD_PIXEL`, `LCD_CIRCLE` (section 6.23), `LCD_LINE` (section 6.24) and
`LCD_TEXT` (section 6.25) and `TOUCH_DRAW` (section 6.26) drive and check
the 480 × 272 RK043FN48H panel of the board through the LTDC [N4] [I7] [I8].
The following rules apply to the eleven commands.

| Item | Rule |
|:--|:--|
| Prerequisite | Until `LCD_INIT` has succeeded in the current session, every LCD command except `LCD_INIT` SHALL return `status=ERR code=BUSY` and SHALL NOT change any state. |
| Colour | RGB565: red in bits 15:11, green in bits 10:5, blue in bits 4:0. A `color` or `bg` argument is `0x` followed by 1 to 4 hexadecimal digits, at most `0xFFFF`; a `color` result is `0x` followed by exactly 4 digits. Digit case follows section 6.6. |
| Framebuffer | 480 × 272 RGB565 pixels, 261120 bytes, row by row from the top-left pixel: pixel (x, y) is the 16-bit word at `fb_addr + 2 × (y × 480 + x)`. It SHALL start at `0x20010000`, the first address of the 256 KB SRAM. |
| Content | The content of the framebuffer is undefined until `LCD_INIT` has succeeded. |

Firmware requirements:

- Before the readiness banner, the firmware SHALL run the core at 216 MHz
  from the 25 MHz HSE through the main PLL, and the QUADSPI at HCLK / 2.
- If the HSE does not start, the firmware SHALL keep the core on HSI, still
  send the readiness banner, and return `status=ERR code=DEVICE_ERROR` to
  every `LCD_INIT`.
- The data cache SHALL be disabled, so that the LTDC and `LCD_PIXEL` read the
  values written by the CPU.

> **Note (informative):** The LCD commands check the LTDC registers, the
> pixel clock, the scan and the framebuffer memory. They do not check the
> light emitted by the panel, its colours, or the signals on the board
> traces: an operator or an optical sensor is needed for that. If the data
> cache is enabled in a later firmware, the framebuffer must be cleaned
> after each write and invalidated before each read.

### 6.13 `LCD_INIT`

`LCD_INIT` brings up the panel with a black frame.

| Item | Specification |
|:--|:--|
| Arguments | None. |
| Success result | No result field. |
| Error codes | `INVALID_ARGUMENT` if any argument is present. `DEVICE_ERROR` if the core does not run from the HSE (section 6.12). `DEVICE_TIMEOUT` if the PLLSAI does not lock within the firmware's internal time limit. `BAD_REQUEST` as defined in section 5.2.1. |
| Timeout | 2 s. |
| Side effects | PLLSAI running with a 9 MHz pixel clock; the 28 LCD data and control pins in alternate function mode; LTDC enabled with a black background; every framebuffer pixel `0x0000`; layer 1 enabled on the framebuffer; panel enable (LCD_DISP, PI12) and backlight (LCD_BL_CTRL, PK3) driven high. |

Firmware requirements:

- The firmware SHALL perform the steps in this order: pixel clock, pins,
  LTDC timings and background, framebuffer cleared, layer 1 enabled, then
  panel enable and backlight. The undriven panel shows white, so the first
  image shown is the black frame.
- `LCD_INIT` MAY be sent again in the same session. It then performs the
  same steps and clears the framebuffer again. A PLLSAI already running at
  9 MHz SHALL be kept running.

Example (informative):

```text
CMD id=10 command=LCD_INIT
RESULT id=10 status=OK
END id=10
```

### 6.14 `LCD_CLOCK`

`LCD_CLOCK` reports the state of the PLLSAI and the pixel clock computed from
the RCC registers [N4].

| Item | Specification |
|:--|:--|
| Arguments | None. |
| Success result | `pllsai=<locked\|off> pixel_hz=<n>` |
| Error codes | `BUSY` before `LCD_INIT` (section 6.12). `INVALID_ARGUMENT` if any argument is present. `BAD_REQUEST` as defined in section 5.2.1. |
| Timeout | 2 s. |
| Side effects | None. |

Result fields:

| Field | Value |
|:--|:--|
| `pllsai` | `locked` if `PLLSAIRDY` is set in `RCC_CR`, `off` otherwise. |
| `pixel_hz` | Unsigned decimal integer: the PLL input clock (25000000 if `RCC_PLLCFGR` selects the HSE, 16000000 for HSI) / `PLLM` × `PLLSAIN` / `PLLSAIR` / the `PLLSAIDIVR` divider of `RCC_DCKCFGR1`, rounded down. For the board: `9000000`. |

Example (informative):

```text
CMD id=11 command=LCD_CLOCK
RESULT id=11 status=OK pllsai=locked pixel_hz=9000000
END id=11
```

### 6.15 `LCD_TIMING`

`LCD_TIMING` reports the panel timings decoded from the LTDC registers
`LTDC_SSCR`, `LTDC_BPCR`, `LTDC_AWCR` and `LTDC_TWCR` [N4].

| Item | Specification |
|:--|:--|
| Arguments | None. |
| Success result | `hsw=<n> hbp=<n> width=<n> hfp=<n> vsw=<n> vbp=<n> height=<n> vfp=<n>` |
| Error codes | `BUSY` before `LCD_INIT` (section 6.12). `INVALID_ARGUMENT` if any argument is present. `BAD_REQUEST` as defined in section 5.2.1. |
| Timeout | 2 s. |
| Side effects | None. |

Result fields, unsigned decimal integers in pixel clocks (horizontal) or
lines (vertical):

| Field | Value |
|:--|:--|
| `hsw`, `vsw` | Synchronization width: `HSW` + 1, `VSH` + 1 (`LTDC_SSCR`). |
| `hbp`, `vbp` | Back porch: `AHBP` − `HSW`, `AVBP` − `VSH` (`LTDC_BPCR`). |
| `width`, `height` | Active area: `AAW` − `AHBP`, `AAH` − `AVBP` (`LTDC_AWCR`). |
| `hfp`, `vfp` | Front porch: `TOTALW` − `AAW`, `TOTALH` − `AAH` (`LTDC_TWCR`). |

For the board, the total frame is 531 × 288 pixel clocks and lines, that is
58.85 frames per second at 9 MHz.

Example (informative):

```text
CMD id=12 command=LCD_TIMING
RESULT id=12 status=OK hsw=1 hbp=42 width=480 hfp=8 vsw=10 vbp=2 height=272 vfp=4
END id=12
```

### 6.16 `LCD_LAYER`

`LCD_LAYER` reports the configuration of LTDC layer 1 [N4].

| Item | Specification |
|:--|:--|
| Arguments | None. |
| Success result | `enabled=<0\|1> format=<format> fb_addr=0x<8 hexadecimal digits> x=<n> y=<n> width=<n> height=<n>` |
| Error codes | `BUSY` before `LCD_INIT` (section 6.12). `INVALID_ARGUMENT` if any argument is present. `BAD_REQUEST` as defined in section 5.2.1. |
| Timeout | 2 s. |
| Side effects | None. |

Result fields:

| Field | Value |
|:--|:--|
| `enabled` | `1` if `LEN` is set in `LTDC_L1CR`, `0` otherwise. |
| `format` | Pixel format, from `LTDC_L1PFCR`: `argb8888`, `rgb888`, `rgb565`, `argb1555`, `argb4444`, `l8`, `al44` or `al88`. |
| `fb_addr` | Framebuffer address, from `LTDC_L1CFBAR`, in uppercase hexadecimal. |
| `x`, `y` | Top-left corner of the layer window in the active area, unsigned decimal integers: `WHSTPOS` − `AHBP` − 1, `WVSTPOS` − `AVBP` − 1. |
| `width`, `height` | Size of the layer window, unsigned decimal integers: `WHSPPOS` − `WHSTPOS` + 1, `WVSPPOS` − `WVSTPOS` + 1. |

Example (informative):

```text
CMD id=13 command=LCD_LAYER
RESULT id=13 status=OK enabled=1 format=rgb565 fb_addr=0x20010000 x=0 y=0 width=480 height=272
END id=13
```

### 6.17 `LCD_SCAN`

`LCD_SCAN` observes the LTDC scan during a time window: it counts the frames
from the current position register `LTDC_CPSR`, and reports a FIFO underrun
flagged in `LTDC_ISR` [N4].

| Item | Specification |
|:--|:--|
| Arguments | `ms` (required): length of the window in milliseconds, unsigned decimal integer from 100 to 1000. |
| Success result | `frames=<n> underrun=<0\|1>` |
| Error codes | `BUSY` before `LCD_INIT` (section 6.12). `INVALID_ARGUMENT` if `ms` is missing, malformed or out of range, or if any other argument is present. `BAD_REQUEST` as defined in section 5.2.1. |
| Timeout | 2 s. |
| Side effects | The FIFO underrun flag `FUIF` is cleared at the start of the window. |

Result fields:

| Field | Value |
|:--|:--|
| `frames` | Number of frame starts seen during the window, unsigned decimal integer: the times the line position `CYPOS` read from `LTDC_CPSR` is lower than the previous value read. `0` if the scan is stopped. |
| `underrun` | `1` if `FUIF` is set in `LTDC_ISR` at the end of the window, `0` otherwise. |

Firmware requirements:

- The firmware SHALL read `LTDC_CPSR` at least once per millisecond during
  the whole window, so that no frame start is missed (a frame lasts 17 ms for
  the board), and SHALL measure the window with its 1 ms time base.

Host requirements:

- The host SHALL accept a `frames` value within 1 of `pixel_hz` × `ms` /
  (1000 × total width × total height), where the total width and height are
  the sums of the `LCD_TIMING` fields. For the board and `ms=1000`: 58 or 59.

Example (informative):

```text
CMD id=14 command=LCD_SCAN ms=1000
RESULT id=14 status=OK frames=59 underrun=0
END id=14
```

### 6.18 `LCD_FILL`

`LCD_FILL` sets every pixel of the framebuffer to one colour.

| Item | Specification |
|:--|:--|
| Arguments | `color` (required): RGB565 colour, as defined in section 6.12. |
| Success result | No result field. |
| Error codes | `BUSY` before `LCD_INIT` (section 6.12). `INVALID_ARGUMENT` if `color` is missing, malformed or above `0xFFFF`, or if any other argument is present. `BAD_REQUEST` as defined in section 5.2.1. |
| Timeout | 2 s. |
| Side effects | The 130560 pixels of the framebuffer take the colour, which the panel shows from the next frame. |

Example (informative), red:

```text
CMD id=15 command=LCD_FILL color=0xF800
RESULT id=15 status=OK
END id=15
```

### 6.19 `LCD_PIXEL`

`LCD_PIXEL` reads one pixel of the framebuffer.

| Item | Specification |
|:--|:--|
| Arguments | `x` (required): column, unsigned decimal integer from 0 to 479. `y` (required): row, unsigned decimal integer from 0 to 271. Both without leading zeros. |
| Success result | `color=0x<4 hexadecimal digits>` |
| Error codes | `BUSY` before `LCD_INIT` (section 6.12). `INVALID_ARGUMENT` if an argument is missing, malformed or out of range, or if any other argument is present. `BAD_REQUEST` as defined in section 5.2.1. |
| Timeout | 2 s. |
| Side effects | None. |

Result fields:

| Field | Value |
|:--|:--|
| `color` | The RGB565 value of pixel (x, y) in the framebuffer (section 6.12), in uppercase hexadecimal. |

Example (informative):

```text
CMD id=16 command=LCD_PIXEL x=479 y=271
RESULT id=16 status=OK color=0xF800
END id=16
```

### 6.20 Touch commands

`TOUCH_ID`, `TOUCH_READ` and `TOUCH_DRAW` (section 6.26) check the FT5336
capacitive touch controller of the panel [N7] [N8], on I2C3 (SCL on PH7, SDA
on PH8), at the 7-bit address `0x38`, at 100 kHz [I7]. The following rules
apply to the three commands.

| Item | Rule |
|:--|:--|
| Prerequisite | None for `TOUCH_ID` and `TOUCH_READ`: they do not depend on `LCD_INIT` and never return `BUSY`. `TOUCH_DRAW` draws in the framebuffer, so it is also an LCD command and follows the prerequisite of section 6.12. The first touch command of a session that reaches the controller configures I2C3 [N4]. |
| Start time | The reset of the FT5336 is the reset of the MCU (NRST), and the controller answers at least 200 ms after it [N7]. The firmware SHALL NOT address the controller before 300 ms after its own start. A touch command received earlier SHALL wait until then: its `RESULT` MAY come up to 300 ms after the start of the firmware, within the response timeout. |
| Coordinates | Column `x` from 0 at the left, row `y` from 0 at the top of the 480 × 272 screen, in decimal without leading zeros, as reported by the controller, without scaling. The controller axes are swapped to screen axes (screen x is the controller Y register). |
| Number of points | Bits 3:0 of the `TD_STATUS` register (`0x02`) [N8]. A value above 5 is not a touch: the firmware SHALL report `points=0`, as the controller driver of [N8] does. |
| Errors | `DEVICE_TIMEOUT` if the controller does not answer: no acknowledge of its address or of a byte, or a wait beyond the firmware's internal time limit. `DEVICE_ERROR` on an I2C bus error or a lost arbitration. |

> **Note (informative):** The touch commands cannot tell an intended touch
> from an accidental one. A test that expects `points=0` requires that
> nobody touches the screen while it runs. I2C3 also carries the audio
> codec, which the firmware does not drive.

### 6.21 `TOUCH_ID`

`TOUCH_ID` reads the chip identifier register of the controller (`0xA8`)
[N8].

| Item | Specification |
|:--|:--|
| Arguments | None. |
| Success result | `chip_id=0x<2 hexadecimal digits>` |
| Error codes | `INVALID_ARGUMENT` if any argument is present. `DEVICE_TIMEOUT` and `DEVICE_ERROR` as defined in section 6.20. `BAD_REQUEST` as defined in section 5.2.1. |
| Timeout | 2 s. |
| Side effects | The first touch command of a session configures I2C3 (section 6.20). |

Result fields:

| Field | Value |
|:--|:--|
| `chip_id` | The identifier register, in uppercase hexadecimal. For the FT5336: `0x51`. The key is not `id`, a reserved key (section 5.2.1). |

Example (informative):

```text
CMD id=17 command=TOUCH_ID
RESULT id=17 status=OK chip_id=0x51
END id=17
```

### 6.22 `TOUCH_READ`

`TOUCH_READ` reads the number of points touched and the position of the
first one, in one transfer from the registers `0x02` to `0x06` [N8].

| Item | Specification |
|:--|:--|
| Arguments | None. |
| Success result | `points=<n>`, then `x=<x> y=<y>` when `points` is 1 or more. |
| Error codes | `INVALID_ARGUMENT` if any argument is present. `DEVICE_TIMEOUT` and `DEVICE_ERROR` as defined in section 6.20. `BAD_REQUEST` as defined in section 5.2.1. |
| Timeout | 2 s. |
| Side effects | The first touch command of a session configures I2C3 (section 6.20). |

Result fields:

| Field | Value |
|:--|:--|
| `points` | Number of points touched, from 0 to 5, in decimal. |
| `x` | Column of the first point (section 6.20). Present only when `points` is 1 or more. |
| `y` | Row of the first point (section 6.20). Present only when `points` is 1 or more. |

Examples (informative), untouched, then touched near the top-left corner:

```text
CMD id=18 command=TOUCH_READ
RESULT id=18 status=OK points=0
END id=18
CMD id=19 command=TOUCH_READ
RESULT id=19 status=OK points=1 x=15 y=7
END id=19
```

### 6.23 `LCD_CIRCLE`

`LCD_CIRCLE` fills a disc of the framebuffer with one colour, for example a
target for the operator to touch (section 6.22). It is an LCD command: the
rules of section 6.12 apply.

| Item | Specification |
|:--|:--|
| Arguments | `x` (required): column of the centre, unsigned decimal integer from 0 to 479. `y` (required): row of the centre, unsigned decimal integer from 0 to 271. `radius` (required): radius in pixels, unsigned decimal integer from 1 to 100. All three without leading zeros. `color` (required): RGB565 colour, as defined in section 6.12. |
| Success result | No result field. |
| Error codes | `BUSY` before `LCD_INIT` (section 6.12). `INVALID_ARGUMENT` if an argument is missing, malformed or out of range, or if any other argument is present; the framebuffer is then unchanged. `BAD_REQUEST` as defined in section 5.2.1. |
| Timeout | 2 s. |
| Side effects | Every pixel (px, py) of the framebuffer with (px − x)² + (py − y)² ≤ radius² takes the colour, which the panel shows from the next frame. The part of the disc outside the framebuffer is not drawn, and the other pixels are unchanged. |

Example (informative), a black disc of radius 20 at the centre of the
screen:

```text
CMD id=20 command=LCD_CIRCLE x=240 y=136 radius=20 color=0x0000
RESULT id=20 status=OK
END id=20
```

### 6.24 `LCD_LINE`

`LCD_LINE` draws a stroke of discs from one point to another, the way a
finger draws on the screen: one exchange draws a whole segment, where
`LCD_CIRCLE` draws one disc. It is an LCD command: the rules of section 6.12
apply.

| Item | Specification |
|:--|:--|
| Arguments | `x0`, `y0` (required): start point. `x1`, `y1` (required): end point. Columns are unsigned decimal integers from 0 to 479, rows from 0 to 271. `radius` (required): radius of the discs in pixels, unsigned decimal integer from 1 to 20. All without leading zeros. `color` (required): RGB565 colour, as defined in section 6.12. |
| Success result | No result field. |
| Error codes | `BUSY` before `LCD_INIT` (section 6.12). `INVALID_ARGUMENT` if an argument is missing, malformed or out of range, or if any other argument is present; the framebuffer is then unchanged. `BAD_REQUEST` as defined in section 5.2.1. |
| Timeout | 2 s. |
| Side effects | The discs of section 6.23, of the given radius and colour, are drawn at these centres: (x0, y0); then, with dx = x1 − x0, dy = y1 − y0 and n = max(\|dx\|, \|dy\|) / 2 rounded down, (x0 + dx × i / n, y0 + dy × i / n) for i from 1 to n, each division rounded toward zero; then (x1, y1). Consecutive centres are at most 2 pixels apart on each axis: from a radius of 2 the stroke has no gap, while with a radius of 1 a slanted stroke is dotted. The part outside the framebuffer is not drawn, and the other pixels are unchanged. |

Example (informative), a black stroke of radius 4 across the screen:

```text
CMD id=21 command=LCD_LINE x0=40 y0=136 x1=440 y1=136 radius=4 color=0x0000
RESULT id=21 status=OK
END id=21
```

### 6.25 `LCD_TEXT`

`LCD_TEXT` draws 1 to 20 characters side by side on one line. It is an LCD
command: the rules of section 6.12 apply.

| Item | Specification |
|:--|:--|
| Arguments | `x` (required): left column of the first character, unsigned decimal integer from 0 to 479. `y` (required): top row of the characters, unsigned decimal integer from 0 to 271. Both without leading zeros. `font` (required): `1bpp` or `4bpp`. `color` (required): RGB565 colour of the text, `bg` (required): RGB565 colour behind it, as defined in section 6.12. `data` (required): the characters, 2 to 40 hexadecimal digits, an even number of them, two per byte, the leftmost character first; digit case follows section 6.6. Each byte is from 0x20 to 0x7E. |
| Success result | No result field. |
| Error codes | `BUSY` before `LCD_INIT` (section 6.12). `INVALID_ARGUMENT` if an argument is missing, malformed or out of range, or if any other argument is present; the framebuffer is then unchanged. `BAD_REQUEST` as defined in section 5.2.1. |
| Timeout | 2 s. |
| Side effects | Character i of `data`, counted from 0, takes the cell of 8 × 16 pixels whose top-left pixel is (x + 8 × i, y). Every pixel of the cell is written with the colour of its level, which the panel shows from the next frame. There is no wrap: the part of a cell outside the framebuffer is not drawn, and the other pixels are unchanged. |

The level of a pixel is an integer from 0, the background, to 15, the text.
It comes from the glyph of the character, stored in the repository file of
the font:

| `font` | File | Bytes per glyph | Bytes per row | Level of a pixel |
|:--|:--|--:|--:|:--|
| `1bpp` | `stm32f7508-dk/board/common/font/mono_8x16_1bpp.h` | 16 | 1 | 15 if its bit is 1, 0 if it is 0 |
| `4bpp` | `stm32f7508-dk/board/common/font/mono_8x16_4bpp.h` | 64 | 4 | The value of its 4 bits |

The glyphs follow each other in the order of their codes, from 0x20 to 0x7E.
The rows of a glyph are stored from the top, the pixels of a row from the
left, in the high bits of a byte first.

The colour of level l is computed on each RGB565 component, red, green and
blue, where b is the component of `bg` and c the component of `color`. The
division is an integer division, rounded down:

```text
(b × (15 − l) + c × l + 7) / 15
```

Level 0 is then exactly `bg`, and level 15 exactly `color`. There is no gamma
correction.

> **Note (informative):** The text is sent in hexadecimal because a value
> contains neither a space nor `=` (section 2.3). The longest request is 120
> bytes long.

Example (informative), `Hello` in white on black at the top left of the
screen:

```text
CMD id=22 command=LCD_TEXT x=0 y=0 font=4bpp color=0xFFFF bg=0x0000 data=48656C6C6F
RESULT id=22 status=OK
END id=22
```

### 6.26 `TOUCH_DRAW`

`TOUCH_DRAW` starts or stops a drawing mode. While the mode runs, the
firmware follows a finger on the screen by itself, as the 10-touch-paint
application does, and keeps answering the other requests. It is both a touch
command and an LCD command: the rules of sections 6.12 and 6.20 apply.

| Item | Specification |
|:--|:--|
| Arguments | `state` (required): `on` or `off`. With `on`: `radius` (required), radius of the discs in pixels, unsigned decimal integer from 1 to 20, without leading zeros; `color` (required), RGB565 colour, as defined in section 6.12. With `off`: no other argument. |
| Success result | `on`: no result field. `off`: `points=<n> strokes=<n> errors=<n>`. |
| Error codes | `BUSY` before `LCD_INIT` (section 6.12); the controller is then not addressed. `INVALID_ARGUMENT` if an argument is missing, malformed or out of range, or if any other argument is present; the mode, the stored point and the framebuffer are then unchanged. `DEVICE_TIMEOUT` if `on` cannot configure I2C3 (section 6.20); the mode then stays stopped. `BAD_REQUEST` as defined in section 5.2.1. |
| Timeout | 2 s. The start time rule of section 6.20 applies to `on`. |
| Side effects | See below. The first touch command of a session that reaches the controller configures I2C3 (section 6.20). |

Result fields of `off`, counted since the `on` that started the mode, all 0
if the mode was stopped:

| Field | Value |
|:--|:--|
| `points` | Controller reads with 1 point or more, in decimal. Each of them was drawn. |
| `strokes` | Strokes started, in decimal: discs drawn without a stored point. |
| `errors` | Controller reads that failed with `DEVICE_TIMEOUT` or `DEVICE_ERROR` (section 6.20), in decimal. |

`on` starts the mode if it is stopped: the stored point is cleared and the
three counters are set to 0. If the mode already runs, `on` only changes the
radius and the colour: the stroke and the counters go on. `off` stops the
mode and clears the stored point; the framebuffer keeps the drawing.

While the mode runs and no request is being processed, the firmware reads
the controller as `TOUCH_READ` does (section 6.22), at most once every
10 ms, and draws at the first point. It keeps one stored point, the end of
the current stroke:

| Touch read | Stored point | Drawing | Stored point afterwards |
|:--|:--|:--|:--|
| `points=0` | Any | Nothing | Cleared: the stroke ends |
| `points` 1 or more, first point (x, y) | None | The disc of section 6.23 at (x, y), of the mode's radius and colour | (x, y) |
| `points` 1 or more, first point (x, y) | (xp, yp) | The stroke of section 6.24 from (xp, yp) to (x, y), of the mode's radius and colour | (x, y) |
| `DEVICE_TIMEOUT` or `DEVICE_ERROR` | Any | Nothing | Cleared; `errors` grows by 1 and the mode goes on |

A point equal to the stored point gives the stroke of section 6.24 from a
point to itself, which is one disc. The part outside the framebuffer is not
drawn, and the other pixels are unchanged. `LCD_INIT` clears the stored
point; the mode goes on. The mode stops only with `off` or a reset of the
board.

> **Note (informative):** While the mode runs, every touch changes the
> framebuffer. A test that checks pixels, or that expects `points=0` from
> `TOUCH_READ`, needs the mode stopped or nobody touching the screen; the
> host sends `off` at the end of a drawing. `TOUCH_READ` stays available
> during the mode, for example to record the points that are drawn. The
> longest request is 63 bytes long, the longest response 80 bytes.

Example (informative), a drawing of three strokes:

```text
CMD id=23 command=TOUCH_DRAW state=on radius=4 color=0x0000
RESULT id=23 status=OK
END id=23
CMD id=24 command=TOUCH_DRAW state=off
RESULT id=24 status=OK points=212 strokes=3 errors=0
END id=24
```

### 6.27 `QSPI_DUMP`

`QSPI_DUMP` reads up to 4096 bytes from the flash in one request and sends
them in `DATA` records (see section 5.2.1), 32 bytes per record.

| Item | Specification |
|:--|:--|
| Arguments | `addr` (required): first byte, as defined in section 6.6. `len` (required): number of bytes, unsigned decimal integer from 1 to 4096. |
| Data records | ⌈`len` / 32⌉ records, in increasing address order, without gap: `addr=0x<8 hexadecimal digits>` `data=<hexadecimal digits>`. |
| Success result | `len=<decimal>` `crc32=0x<8 hexadecimal digits>` |
| Error codes | `INVALID_ARGUMENT` if an argument is missing, malformed or out of range, if `addr + len` exceeds `0x01000000`, or if any other argument is present. `DEVICE_TIMEOUT` if the flash does not answer. `BAD_REQUEST` as defined in section 5.2.1. |
| Timeout | 2 s. |
| Side effects | None. |

Data fields:

| Field | Value |
|:--|:--|
| `addr` | Address in the flash of the first byte of the record, as defined in section 6.6, with 8 digits. |
| `data` | The bytes from `addr`, as defined in section 6.6: 32 bytes, except in the last record, which holds the remaining 1 to 32 bytes. |

Result fields:

| Field | Value |
|:--|:--|
| `len` | Number of bytes sent in the `DATA` records: the requested `len`. |
| `crc32` | CRC-32 of [N9] of these bytes, in address order. |

Firmware requirements:

- The firmware SHALL check every argument before it sends the first `DATA`
  record: a request rejected with `INVALID_ARGUMENT` has no `DATA` record.
- If the flash does not answer after some `DATA` records have been sent, the
  firmware SHALL send `RESULT` with `status=ERR code=DEVICE_TIMEOUT`, then
  `END`.

Host requirements:

- The host SHALL check that the records follow each other from `addr`, that
  their bytes add up to `len`, and that `crc32` matches them.
- The host SHALL NOT use the bytes of a transaction that ends with
  `status=ERR` as a dump of the zone.

Sizing (informative): the longest `DATA` record, at `id=65535`, is 99 bytes.
A dump of 4096 bytes sends 128 records, about 12.9 KB with their
terminators, in about 1.12 s at 115200 baud: within the 2 s timeout. The
`TOUCH_DRAW` mode (section 6.26) is not served during a dump; the host sends
no byte before `END`, so section 8.2 is met.

Example (informative), 40 bytes of an erased block:

```text
CMD id=7 command=QSPI_DUMP addr=0x00FF0000 len=40
DATA id=7 addr=0x00FF0000 data=FFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFF
DATA id=7 addr=0x00FF0020 data=FFFFFFFFFFFFFFFF
RESULT id=7 status=OK len=40 crc32=0x8CD04C73
END id=7
```

### 6.28 Future commands (informative)

The following example shows how a future peripheral command would use the
same envelope. `SDRAM_TEST` is not part of protocol version 2.0 and SHALL
NOT be implemented until it is specified according to section 6.1.

```text
CMD id=2 command=CAPS
RESULT id=2 status=OK total=2 start=0 names=HELLO,CAPS
END id=2
```

LCD features that do not fit in the 64 KB internal flash could use one of
these designs, to be specified in this section before implementation:

- Images and fonts stored in the QSPI flash, outside the test area, and
  loaded by the programmer before the session. The firmware still runs from
  the internal flash, so it may switch the QUADSPI between indirect mode and
  memory-mapped mode to copy them into the framebuffer.
- A second firmware variant executed in place from the QSPI flash behind a
  bootloader. It cannot use the QUADSPI in indirect mode while it executes
  from the flash, so it would not report the QSPI commands in `CAPS`; the
  host finds the supported commands as defined in section 3.4.


## 7. Error codes

Error codes fall into three categories:

- **Response codes** are sent by the firmware in a correlated `RESULT` record
  (section 7.1).
- **Frame codes** are sent by the firmware in an uncorrelated `ERROR` record
  (section 7.2).
- **Host outcomes** are reported by the host in its test report and are never
  sent on the protocol link (section 7.3).

Response and frame codes SHALL consist of uppercase letters, digits, and
underscores, and SHALL start with a letter.

### 7.1 Response codes

When the firmware cannot complete a request that has a valid ID, it SHALL
send `RESULT id=<id> status=ERR code=<code>` followed by `END id=<id>`, as
defined in section 5.2.1. The `RESULT` record MAY include a `detail=<value>`
field with diagnostic information. The host SHALL NOT rely on the content of
`detail`.

| Code | Condition | Command executed |
|:--|:--|:--|
| `BAD_REQUEST` | The ID is valid, but the request is otherwise malformed: `command` is missing, a key is duplicated, or a reserved key is used as an argument, or an argument token has no = | No |
| `UNKNOWN_COMMAND` | The command name is not implemented by the firmware. | No |
| `INVALID_ARGUMENT` | A required argument is missing, an argument is not recognized, or an argument value is malformed or out of range. | No |
| `BUSY` | The firmware state does not allow the command to start. | No |
| `DEVICE_TIMEOUT` | A peripheral or external device did not respond within the firmware's internal time limit. | Possibly, partially |
| `DEVICE_ERROR` | A peripheral or external device reported an error. | Possibly, partially |
| `INTERNAL` | An unexpected firmware failure occurred, for example a failed internal check. | Possibly, partially |

When the "Command executed" column is "No", the firmware SHALL NOT have
changed any hardware or firmware state while processing the request, and the
host MAY send the request again with a new ID. Otherwise, the host SHALL NOT
assume anything about the state of the hardware.

The firmware SHALL NOT return `UNKNOWN_COMMAND` for a command included in the
list returned by `CAPS`. The host SHALL treat such a response as a protocol
failure.



### 7.2 Frame codes

The firmware sends these codes in an uncorrelated record
`ERROR code=<code>`, without `RESULT` or `END`, as defined in sections 2.4 and
5.2.2.

| Code | Condition |
|:--|:--|
| `LINE_TOO_LONG` | A received line exceeds the maximum line length. |
| `BAD_FRAME` | A received line contains an invalid byte, was affected by a UART framing, noise or overrun error or by a receive-buffer overflow, does not start with `CMD`, or has a missing or invalid `id`. |

The host SHALL treat any `ERROR` record as a protocol failure.

### 7.3 Host outcomes

The host SHALL classify each session or test case with one of the following
outcomes:

| Outcome | Condition |
|:--|:--|
| `PASS` | All expected transactions completed with the expected results. |
| `PROGRAMMING_FAILURE` | Building, programming, or resetting the board failed. |
| `STARTUP_FAILURE` | No valid readiness banner was received before the startup timeout. |
| `INCOMPATIBLE_PROTOCOL` | The banner's protocol major version differs from the one supported by the host (section 3.4). |
| `BUILD_MISMATCH` | The `build` value differs from the expected build identifier (section 6.2). |
| `UNSUPPORTED_COMMAND` | A required command is not in the list returned by `CAPS` (sections 3.4 and 6.3). |
| `UNEXPECTED_RESET` | A readiness banner was received during an active session. |
| `PROTOCOL_FAILURE` | A record violated this specification, an `ERROR` record was received, or a response timeout expired. |
| `FUNCTIONAL_ERROR` | The firmware returned `status=ERR`, or `status=OK` with result values different from those expected by the test case. |



## 8. Timeouts and recovery

### 8.1 Timeout values

The host SHALL measure the following timeouts:

| Timeout | Starts when | Ends when | Value |
|:--|:--|:--|:--|
| Startup timeout | The host releases the board from reset. | A valid readiness banner is received. | 5 s |
| Response timeout | The host has sent the last byte of the request terminator. | The matching `END` record is received. | Specified per command in section 6 |

The host configuration MAY override a timeout value for a test case. Any
overridden value SHALL be recorded in the test report.

### 8.2 Firmware timing requirements

The firmware SHALL send the `END` record of each transaction within the
response timeout of the command, including when the command fails.

Every wait performed by the firmware on hardware, such as polling a
peripheral flag or waiting for an external device, SHALL be bounded by an
internal time limit. This limit SHALL be short enough that the firmware can
send `status=ERR code=DEVICE_TIMEOUT` and `END` before the response timeout
expires.

An activity of the firmware between two requests, such as the `TOUCH_DRAW`
mode (section 6.26), SHALL NOT lose a received byte, and SHALL NOT delay the
`END` of a request beyond its response timeout.

### 8.3 Recovery

The host SHALL apply the following recovery procedure after any of these
events: a response timeout, a `PROTOCOL_FAILURE`, or an `UNEXPECTED_RESET`
(see section 7.3).

1. Record the outcome of the current test case.
2. Stop sending requests and ignore any record still received for the
   current session.
3. Flush the serial receive buffer.
4. Reset the board.
5. Wait for a valid readiness banner within the startup timeout. The new
   session starts with ID 1 (see section 5.1).

If no valid banner is received in step 5, the host SHALL report
`STARTUP_FAILURE` and SHALL stop the test run.

The host SHALL NOT automatically resend a request that timed out, in either
the same session or a new one, because the command may already have changed
the hardware state. The test case that contained the request SHALL be
reported as failed. After a successful recovery, the host MAY continue with
the next test case.

### 8.4 Reporting

The test report SHALL classify each session or test case using the outcomes
defined in section 7.3. For each failure, it SHOULD include the last request
sent and the records received for it.

## 9. References


### 9.1 Normative references

The following documents are required to implement this specification. Where
a reference is dated, only the cited edition applies.

| Ref. | Document | Used for |
|:--|:--|:--|
| [N1] | IETF, *Key words for use in RFCs to Indicate Requirement Levels*, RFC 2119 (BCP 14), March 1997. <https://www.rfc-editor.org/rfc/rfc2119> | Meaning of SHALL, SHOULD, MAY (section 1.1). |
| [N2] | IETF, *Ambiguity of Uppercase vs Lowercase in RFC 2119 Key Words*, RFC 8174 (BCP 14), May 2017. <https://www.rfc-editor.org/rfc/rfc8174> | Key words apply only in uppercase (section 1.1). |
| [N3] | ANSI, *Coded Character Set – 7-Bit American Standard Code for Information Interchange*, ANSI X3.4-1986 (equivalent: ISO/IEC 646, International Reference Version). | Character set and byte values of records (section 2.2). |
| [N4] | STMicroelectronics, *RM0385 Reference manual – STM32F75xxx and STM32F74xxx advanced Arm®-based 32-bit MCUs*, Rev. <x>. <https://www.st.com/resource/en/reference_manual/rm0385-stm32f75xxx-and-stm32f74xxx-advanced-armbased-32bit-mcus-stmicroelectronics.pdf> | USART framing and error flags (FE, ORE) (section 2.4); reset flags of `RCC_CSR` and clearing with `RMVF` (banner `reset` field); GPIO input data register (sections 6.4 and 6.5); QUADSPI indirect mode (sections 6.6 to 6.10); GPIO mode, alternate function and input data registers (section 6.11); PLLSAI and LTDC clock (section 6.14); LTDC timing, layer, position and interrupt registers (sections 6.12 to 6.17); I2C controller, I2C3 kernel clock (`I2C3SEL`) and HSI (`HSION`, `HSIRDY`) (section 6.20). |
| [N5] | Micron, *N25Q128A 128Mb 3V multiple I/O serial flash memory* datasheet. <https://www.micron.com/products/storage/nor-flash/serial-nor> | Instructions, JEDEC identifier, 256-byte page, 4 KB erase block, and maximum erase and program times (sections 6.6 to 6.10). |
| [N6] | STMicroelectronics, *STM32F750x8 datasheet*, alternate function mapping table. <https://www.st.com/resource/en/datasheet/stm32f750n8.pdf> | Expected alternate function of each LCD pin, checked with `GPIO_CONFIG` (section 6.11). |
| [N7] | FocalTech, *FT5336GQQ capacitive touch panel controller* datasheet, version 0.6. | Time from reset to the first access, at least 200 ms (Table 3-5), and SCL frequency range (Table 2-2) (section 6.20). |
| [N8] | STMicroelectronics, *stm32-ft5336* BSP component, commit `8edacf0` (the one used by STM32CubeF7). <https://github.com/STMicroelectronics/stm32-ft5336> | Registers of the FT5336: chip identifier `0xA8` = `0x51`, `TD_STATUS` `0x02` and first point `0x03` to `0x06` (sections 6.21 and 6.22); a `TD_STATUS` count above 5 read as no touch, in `ft5336_TS_DetectTouch` (section 6.20). The FocalTech datasheet has no register map. |
| [N9] | IETF, *GZIP file format specification version 4.3*, RFC 1952, May 1996, section 8. <https://www.rfc-editor.org/rfc/rfc1952> | CRC-32 of `QSPI_DUMP`: reflected polynomial `0xEDB88320`, initial value and final XOR `0xFFFFFFFF`, in the sample code of the section; the CRC of `zlib.crc32` (section 6.27). |

### 9.2 Informative references

The following documents provide background or design examples. They are not
required to implement this specification.

| Ref. | Document | Used for |
|:--|:--|:--|
| [I1] | IETF, *Augmented BNF for Syntax Specifications: ABNF*, RFC 5234 (STD 68), January 2008. <https://www.rfc-editor.org/rfc/rfc5234> | Recommended notation for a formal grammar of records. |
| [I2] | T. Preston-Werner, *Semantic Versioning 2.0.0*. <https://semver.org/spec/v2.0.0.html> | Model for the `major.minor` protocol version (section 3) and the `fw` version. |
| [I3] | USB Implementers Forum, *Class Definitions for Communication Devices*, Revision 1.2, and *PSTN Devices* subclass, Revision 1.2. <https://www.usb.org/document-library/class-definitions-communication-devices-12> | USB CDC-ACM class used by the ST-LINK virtual COM port. |
| [I4] | JEDEC, *JEP106 – Standard Manufacturer's Identification Code*, latest revision. <https://www.jedec.org/standards-documents/docs/jep-106ab> | Manufacturer byte of the JEDEC identifier (section 6.7). |
| [I5] | JEDEC, *JESD216 – Serial Flash Discoverable Parameters (SFDP)*, latest revision. <https://www.jedec.org/standards-documents/docs/jesd216b> | Identification of serial flash devices for future QSPI commands. |
| [I6] | ISO/IEC/IEEE 29119-3, *Software and systems engineering – Software testing – Part 3: Test documentation*. | Structure of test reports (section 8.4). |
| [I7] | STMicroelectronics, *STM32F7508-DK* product page and user manual. <https://www.st.com/en/evaluation-tools/stm32f7508-dk.html> | Board wiring of USART1 to the ST-LINK virtual COM port, of the user LED LD1 to PI1 (sections 6.4 and 6.5), and of the N25Q128A flash to the QUADSPI (section 6.6); wiring of the RK043FN48H panel to the LTDC, LCD_DISP on PI12 and LCD_BL_CTRL on PK3 (sections 6.12 and 6.13); wiring of the touch controller from the MB1191 schematic: I2C3 on PH7 and PH8, address `0x38`, reset on NRST (section 6.20). |
| [I8] | Rocktech, *RK043FN48H 4.3-inch TFT LCD module* datasheet. | Panel timings: synchronization widths, porches and pixel clock (sections 6.13 to 6.15). |

### 9.3 Related open-source projects (informative)

These projects were consulted as design examples on <date>. They are not
endorsed, and the protocol defined here is not compatible with them.

| Project | Relevance |
|:--|:--|
| [STM32 OpenHTF demo](https://github.com/bbmegareve/stm32_openhtf_demo) | STM32 UART command interface driven and checked by host tests, with ST-LINK programming. |
| [PHiLIP](https://github.com/riot-appstore/PHiLIP) | Serial command interface with a Python API and explicit operation results. Its firmware acts as a test fixture rather than as the device under test. |
| [pytest-embedded](https://github.com/espressif/pytest-embedded) | pytest plugins and serial services for embedded targets. |
| [GM65 scanner CDC protocol](https://github.com/Amperstrand/gm65-scanner) | Documented binary framing, command table, and sequence diagram. Used as a framing reference only; this protocol uses text records instead. |
