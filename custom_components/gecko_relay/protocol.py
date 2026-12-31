"""The few messages the relay understands. Everything else is opaque."""

from __future__ import annotations

from datetime import datetime
from enum import Enum

HELLO_START = b"<UNIID>"
HELLO_REPLY = b"<ACKCM>UNIID</ACKCM>"
PING = b"<PINGS>1</PINGS>"
PONG = b"<PINGS>0</PINGS>"
# What the server says to a sender that has not said hello
PONG_UNKNOWN = b"<PINGS>2</PINGS>"
SAY_HELLO_START = b"<BONJR>"
TIME_REQUEST = b"<SYNCH>ATIME</SYNCH>"
TIME_START = b"<SYNCH>TIMEA"
TIME_END = b"</SYNCH>"
TIME_LENGTH = len(TIME_START) + 7 + len(TIME_END)


class Kind(Enum):
    """What a question from the box is about."""

    HELLO = "hello"
    PING = "ping"
    TIME = "time"


def question(data: bytes) -> Kind | None:
    """Return the kind of question the box asks, or None for anything else."""
    if data == PING:
        return Kind.PING
    if data == TIME_REQUEST:
        return Kind.TIME
    if data.startswith(HELLO_START):
        return Kind.HELLO
    return None


def answer(data: bytes) -> Kind | None:
    """Return the kind of question this answers, or None for anything else."""
    if data in (PONG, PONG_UNKNOWN):
        return Kind.PING
    if data == HELLO_REPLY:
        return Kind.HELLO
    if read_time(data) is not None:
        return Kind.TIME
    return None


def wants_hello(data: bytes) -> bool:
    """Tell if the server does not know who is sending."""
    return data == PONG_UNKNOWN or data.startswith(SAY_HELLO_START)


def read_time(data: bytes) -> tuple[datetime, int] | None:
    """Return the local time and the weekday code in a time answer."""
    if (
        len(data) != TIME_LENGTH
        or not data.startswith(TIME_START)
        or not data.endswith(TIME_END)
    ):
        return None
    year, month, day, weekday, hour, minute, second = data[len(TIME_START) :][:7]
    try:
        return datetime(2000 + year, month, day, hour, minute, second), weekday
    except ValueError:
        return None


def build_time(now: datetime, sunday: int) -> bytes:
    """Build a time answer. Monday is 1 and Saturday 6."""
    weekday = now.isoweekday()
    if weekday == 7:
        weekday = sunday
    return (
        TIME_START
        + bytes(
            (
                now.year - 2000,
                now.month,
                now.day,
                weekday,
                now.hour,
                now.minute,
                now.second,
            )
        )
        + TIME_END
    )
