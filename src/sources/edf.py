"""
Reader for EDF and EDF+ files (European Data Format, edfplus.info).

Own implementation (standard library only, ADR-0011): the format is small and
fixed. Used for CPAP memory cards (ResMed), but nothing here is specific to
one vendor.

* Header: 256 bytes plus 256 bytes per signal, ASCII.
* Data: ``records`` data records of ``record_duration`` seconds; in each, every
  signal has ``samples`` 16-bit little-endian integers (digital values).
  Physical value = (digital - dig_min) * (phys_max - phys_min) / (dig_max - dig_min) + phys_min.
* EDF+: a signal named "EDF Annotations" holds Time-stamped Annotation Lists
  (TALs): ``+onset[\\x15duration]\\x14text\\x14...\\x14\\x00``.

Digital values outside the signal's digital range mean "no value" and come
back as None. Start date and time are the device's local time (no zone).
"""

from __future__ import annotations

import sys
from array import array
from dataclasses import dataclass
from datetime import datetime

ANNOTATIONS = "EDF Annotations"


class EdfError(ValueError):
    pass


@dataclass(frozen=True)
class Signal:
    label: str
    transducer: str
    unit: str
    phys_min: float
    phys_max: float
    dig_min: int
    dig_max: int
    prefilter: str
    samples: int  # per data record

    def physical(self, digital: int) -> float | None:
        if digital < self.dig_min or digital > self.dig_max:
            return None
        if self.dig_max == self.dig_min:
            return float(self.phys_min)
        scale = (self.phys_max - self.phys_min) / (self.dig_max - self.dig_min)
        return round((digital - self.dig_min) * scale + self.phys_min, 6)

    def rate_hz(self, record_duration: float) -> float | None:
        return round(self.samples / record_duration, 6) if record_duration > 0 else None


@dataclass
class Header:
    version: str
    patient: str
    recording: str
    start: datetime  # local time of the recording device
    header_bytes: int
    reserved: str  # "EDF+C", "EDF+D" or "" for plain EDF
    records: int
    record_duration: float
    signals: tuple[Signal, ...]

    @property
    def record_bytes(self) -> int:
        return sum(s.samples for s in self.signals) * 2

    @property
    def duration(self) -> float:
        return self.records * self.record_duration


def _text(data: bytes, start: int, width: int) -> str:
    raw = data[start : start + width]
    if len(raw) < width:
        raise EdfError("header too short")
    try:
        return raw.decode("ascii").strip()
    except UnicodeDecodeError:
        raise EdfError("header is not ASCII") from None


def _number(text: str, kind=float):
    try:
        return kind(text)
    except ValueError:
        raise EdfError("invalid number in header") from None


def _start(date: str, time: str) -> datetime:
    try:
        day, month, year = (int(x) for x in date.split("."))
        hour, minute, second = (int(x) for x in time.split("."))
        # EDF: years 85-99 are 1985-1999, 00-84 are 2000-2084.
        return datetime(1900 + year if year >= 85 else 2000 + year, month, day, hour, minute, second)
    except ValueError:
        raise EdfError("invalid start date or time") from None


def read_header(data: bytes) -> Header:
    """Parse the header; ``data`` needs at least the header bytes."""
    count = _number(_text(data, 252, 4), int)
    if not 0 <= count <= 1000:
        raise EdfError("invalid number of signals")
    header_bytes = _number(_text(data, 184, 8), int)
    if header_bytes != 256 * (count + 1):
        raise EdfError("header size does not match the number of signals")

    def field(offset: int, width: int, i: int) -> str:
        return _text(data, 256 + count * offset + i * width, width)

    signals = []
    for i in range(count):
        signals.append(
            Signal(
                label=field(0, 16, i),
                transducer=field(16, 80, i),
                unit=field(96, 8, i),
                phys_min=_number(field(104, 8, i)),
                phys_max=_number(field(112, 8, i)),
                dig_min=_number(field(120, 8, i), int),
                dig_max=_number(field(128, 8, i), int),
                prefilter=field(136, 80, i),
                samples=_number(field(216, 8, i), int),
            )
        )
    reserved = _text(data, 192, 44)
    return Header(
        version=_text(data, 0, 8),
        patient=_text(data, 8, 80),
        recording=_text(data, 88, 80),
        start=_start(_text(data, 168, 8), _text(data, 176, 8)),
        header_bytes=header_bytes,
        reserved=reserved[:5] if reserved.startswith("EDF+") else "",
        records=_number(_text(data, 236, 8), int),
        record_duration=_number(_text(data, 244, 8)),
        signals=tuple(signals),
    )


MAX_SAMPLES = 65_536  # per signal and record
MAX_RECORDS = 100_000  # a night in one-minute records is a few hundred; STR.edf holds one per day


class EdfFile:
    def __init__(self, data: bytes):
        self.header = read_header(data)
        self.data = data
        h = self.header
        # The header decides how long kindly loops: a few hundred bytes claiming 99,999,999 empty records
        # kept the worker busy for hours (test of 2026-12-07, U-1). Checked against the file itself.
        if h.record_bytes <= 0 or any(not 0 < s.samples <= MAX_SAMPLES for s in h.signals):
            raise EdfError("records without samples")
        fitting = (len(data) - h.header_bytes) // h.record_bytes
        if h.records < 0:
            # -1 means "unknown" (still being written); derive it from the size.
            h.records = fitting
        if h.records > fitting:
            raise EdfError("file is shorter than its header says")
        if h.records > MAX_RECORDS:
            raise EdfError("too many records")

    def signal(self, label: str) -> int:
        for i, s in enumerate(self.header.signals):
            if s.label == label:
                return i
        raise KeyError(label)

    def digital(self, record: int, index: int) -> array:
        """The digital samples of one signal in one data record."""
        h = self.header
        offset = h.header_bytes + record * h.record_bytes + 2 * sum(s.samples for s in h.signals[:index])
        values = array("h")
        values.frombytes(self.data[offset : offset + 2 * h.signals[index].samples])
        if sys.byteorder == "big":
            values.byteswap()
        return values

    def physical(self, record: int, index: int) -> list[float | None]:
        signal = self.header.signals[index]
        return [signal.physical(v) for v in self.digital(record, index)]

    def annotations(self) -> list[tuple[float, float | None, str]]:
        """All annotations as (onset in seconds from start, duration or None, text).
        The time-keeping entries without text are left out."""
        indexes = [i for i, s in enumerate(self.header.signals) if s.label == ANNOTATIONS]
        found = []
        for record in range(self.header.records):
            for index in indexes:
                h = self.header
                offset = h.header_bytes + record * h.record_bytes + 2 * sum(s.samples for s in h.signals[:index])
                raw = self.data[offset : offset + 2 * h.signals[index].samples]
                found += parse_tals(raw)
        return found


def parse_tals(raw: bytes) -> list[tuple[float, float | None, str]]:
    found = []
    for tal in raw.split(b"\x00"):
        if not tal:
            continue
        parts = tal.split(b"\x14")
        timing, texts = parts[0], [p for p in parts[1:] if p]
        onset_text, _, duration_text = timing.partition(b"\x15")
        try:
            onset = float(onset_text.decode("ascii"))
            duration = float(duration_text.decode("ascii")) if duration_text else None
        except (UnicodeDecodeError, ValueError):
            raise EdfError("invalid annotation") from None
        for text in texts:
            found.append((onset, duration, text.decode("utf-8", "replace")))
    return found
