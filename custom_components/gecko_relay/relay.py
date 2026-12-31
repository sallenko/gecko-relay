"""Pass messages between an in.touch2 box and Gecko's server.

This module does not depend on Home Assistant.

Rules:
- Messages are passed on unchanged and at once, or dropped. They are never
  stored or sent again, so a command cannot arrive late. The only message kept is
  the box's own hello, which is needed to register again on a new connection.
- The relay itself only ever creates the hello answer, the ping, the ping answer
  and the time answer. It cannot create a command.
- Only the box and Gecko's server are listened to.
- The relay needs an address of its own. The box sends its answers to anyone with
  the server's address to the server's port, so a Gecko integration that shares the
  address gets no answers.
"""

from __future__ import annotations

import asyncio
import contextlib
import ipaddress
import logging
import socket
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime

from .const import MODE_GECKO_FIRST, SOURCE_GECKO, SOURCE_LOCAL
from .protocol import (
    HELLO_REPLY,
    PING,
    PONG,
    Kind,
    answer,
    build_time,
    question,
    read_time,
    wants_hello,
)

_LOGGER = logging.getLogger(__name__)


@dataclass
class Timing:
    """Waiting times in seconds."""

    answer: float = 3.0
    probe: float = 3.0
    attempts: int = 6
    pause: float = 60.0
    max_pause: float = 300.0
    misses: int = 3
    box_silent: float = 70.0
    check: float = 20.0
    hello_again: float = 10.0


@dataclass
class State:
    """What is kept over a restart."""

    mode: str = MODE_GECKO_FIRST
    hello: bytes | None = None
    sunday: int = 0
    last_sync: datetime | None = None
    last_source: str | None = None


@dataclass
class Counters:
    """Counts only. Contents are never logged or kept."""

    to_gecko: int = 0
    to_box: int = 0
    dropped: int = 0
    ignored: int = 0
    connections: int = 0


class _Protocol(asyncio.DatagramProtocol):
    def __init__(self, received: Callable[[bytes, tuple[str, int]], None]) -> None:
        self._received = received
        self.closed = asyncio.Event()

    def datagram_received(self, data: bytes, addr: tuple[str, int]) -> None:
        self._received(data, addr)

    def connection_lost(self, exc: Exception | None) -> None:
        self.closed.set()

    def error_received(self, exc: Exception) -> None:
        _LOGGER.debug("Network error: %s", type(exc).__name__)


@dataclass
class Relay:
    """The relay."""

    address: str
    box: str
    server: str
    port: int
    now: Callable[[], datetime]
    clock_ok: Callable[[], bool | None]
    changed: Callable[[], None]
    save: Callable[[], None]
    state: State = field(default_factory=State)
    timing: Timing = field(default_factory=Timing)
    server_port: int | None = None
    allow_private_server: bool = False

    def __post_init__(self) -> None:
        """Set up what is not configuration."""
        self.counters = Counters()
        self.server_ok = False
        self._box_transport: asyncio.DatagramTransport | None = None
        self._box_addr: tuple[str, int] | None = None
        self._box_heard: float | None = None
        self._box_confirmed = False
        self._upstream: asyncio.DatagramTransport | None = None
        self._pending: dict[Kind, asyncio.TimerHandle] = {}
        self._unanswered: set[Kind] = set()
        self._missed = 0
        self._registered = False
        self._hello_sent = 0.0
        self._own_ping: asyncio.TimerHandle | None = None
        self._check: asyncio.TimerHandle | None = None
        self._task: asyncio.Task[None] | None = None
        self._probe: asyncio.Future[None] | None = None

    # Start and stop

    async def start(self) -> None:
        """Listen for the box. Raises OSError if the address or port is not free."""
        loop = asyncio.get_running_loop()
        transport, protocol = await loop.create_datagram_endpoint(
            lambda: _Protocol(self._from_box),
            local_addr=(self.address, self.port),
            family=socket.AF_INET,
        )
        self._box_transport = transport
        self._box_closed = protocol.closed
        self._begin_connect()
        self._check = loop.call_later(self.timing.check, self._check_connection)

    async def stop(self) -> None:
        """Close everything."""
        if self._check is not None:
            self._check.cancel()
            self._check = None
        await self._stop_upstream()
        if self._box_transport is not None:
            self._box_transport.close()
            self._box_transport = None
            await self._box_closed.wait()  # The port is free only after this

    async def set_mode(self, mode: str) -> None:
        """Change mode."""
        if mode == self.state.mode:
            return
        self.state.mode = mode
        waiting = list(self._pending)
        await self._stop_upstream()
        for kind in waiting:
            self._answer(kind)
        self._begin_connect()
        self.save()
        self.changed()

    @property
    def box_ok(self) -> bool:
        """Tell if the box uses the relay.

        A box that does so says hello, or asks something at least every 20 seconds.
        One single message is not enough: the box can send that here even if it
        uses Gecko's server directly, and then it must not be registered from here.
        """
        return self._box_confirmed and self._heard_recently

    @property
    def _heard_recently(self) -> bool:
        return (
            self._box_heard is not None
            and time.monotonic() - self._box_heard < self.timing.box_silent
        )

    # From the box

    def _from_box(self, data: bytes, addr: tuple[str, int]) -> None:
        if addr[0] != self.box:
            self.counters.ignored += 1
            return
        was_ok = self.box_ok
        kind = question(data)
        if kind is None and not was_ok:
            self.counters.dropped += 1
            return
        if kind is not None:
            self._box_confirmed = kind is Kind.HELLO or self._heard_recently
            self._box_heard = time.monotonic()
            self._box_addr = addr
        if kind is Kind.HELLO and data != self.state.hello:
            self.state.hello = data
            self.save()
        if kind is not None:
            self._unanswered.discard(kind)
        if self._upstream is not None and self.server_ok and self.box_ok:
            if kind is Kind.HELLO:
                self._registered = True
                self._hello_sent = time.monotonic()
            elif not self._registered:
                self._say_hello()
            self._upstream.sendto(data)
            self.counters.to_gecko += 1
            if kind is not None:
                self._wait_for(kind)
        elif kind is not None:
            self._answer(kind)
        else:
            self.counters.dropped += 1
        if self.box_ok != was_ok:
            self.changed()

    def _say_hello(self) -> None:
        """Register the box with the server on this connection."""
        if self._upstream is not None and self.state.hello is not None:
            self._upstream.sendto(self.state.hello)
            self._registered = True
            self._hello_sent = time.monotonic()

    def _wait_for(self, kind: Kind) -> None:
        if kind in self._pending:
            return  # Asked again: the first question still sets the time limit
        self._pending[kind] = asyncio.get_running_loop().call_later(
            self.timing.answer, self._no_answer, kind
        )

    def _no_answer(self, kind: Kind) -> None:
        self._pending.pop(kind, None)
        if not self._answer(kind):
            self._unanswered.add(kind)
        self._miss()

    def _miss(self) -> None:
        self._missed += 1
        if self._missed >= self.timing.misses:
            _LOGGER.info("Gecko's server stopped answering")
            self._begin_connect()

    def _answer(self, kind: Kind) -> bool:
        """Answer the box from here. False if it cannot be answered."""
        if kind is Kind.PING:
            self._to_box(PONG)
        elif kind is Kind.HELLO:
            self._to_box(HELLO_REPLY)
        elif not self.clock_ok():
            _LOGGER.warning("Time not sent: this computer's clock is not confirmed")
            return False
        else:
            self._to_box(build_time(self.now(), self.state.sunday))
            self._synced(SOURCE_LOCAL)
        return True

    # From Gecko

    def _from_server(self, data: bytes) -> None:
        kind = answer(data)
        unknown = wants_hello(data)
        if (
            (kind is not None or unknown)
            and self._probe is not None
            and not self._probe.done()
        ):
            self._probe.set_result(None)
            return
        if (
            unknown
            and self.box_ok
            and time.monotonic() - self._hello_sent > self.timing.hello_again
        ):
            self._say_hello()
        if unknown and kind is None:
            self._missed = 0
        if kind is None:
            if self.box_ok:
                self._to_box(data)
            else:
                self.counters.dropped += 1
            return
        self._missed = 0
        if self._own_ping is not None:
            self._own_ping.cancel()
            self._own_ping = None
        if (handle := self._pending.pop(kind, None)) is not None:
            handle.cancel()
        elif kind in self._unanswered:
            self._unanswered.discard(kind)
        else:
            return  # Too late, the box already has an answer
        self._to_box(data)
        if kind is Kind.TIME and (read := read_time(data)) is not None:
            when, weekday = read
            if when.isoweekday() == 7 and weekday in (0, 7):
                self.state.sunday = weekday
            self._synced(SOURCE_GECKO)

    def _to_box(self, data: bytes) -> None:
        if self._box_transport is None or self._box_addr is None:
            return
        self._box_transport.sendto(data, self._box_addr)
        self.counters.to_box += 1

    def _synced(self, source: str) -> None:
        self.state.last_sync = self.now()
        self.state.last_source = source
        self.save()
        self.changed()

    # The connection to Gecko

    def _check_connection(self) -> None:
        """Keep the status true while the box is silent.

        The hello is only sent while the box uses the relay. Otherwise Gecko would
        send the app's messages here instead of to the box.
        """
        self._check = asyncio.get_running_loop().call_later(
            self.timing.check, self._check_connection
        )
        if self._upstream is None or not self.server_ok or self.box_ok:
            return
        if self._registered:
            self._begin_connect()
        elif self._own_ping is None:
            self._upstream.sendto(PING)
            self._own_ping = asyncio.get_running_loop().call_later(
                self.timing.answer, self._no_own_answer
            )

    def _no_own_answer(self) -> None:
        self._own_ping = None
        self._miss()

    def _begin_connect(self) -> None:
        self._set_server_ok(False)
        if self.state.mode != MODE_GECKO_FIRST:
            return
        if self._task is None or self._task.done():
            self._task = asyncio.get_running_loop().create_task(self._connect())

    async def _connect(self) -> None:
        """Try new connections until one is answered.

        Some of the connections to Gecko's server are never answered. A new
        source port gives another chance.
        """
        pause = self.timing.pause
        while True:
            for _ in range(self.timing.attempts):
                try:
                    if await self._try_connection():
                        self._missed = 0
                        self.counters.connections += 1
                        self._set_server_ok(True)
                        return
                except (OSError, UnicodeError) as err:
                    _LOGGER.debug("No connection: %s", type(err).__name__)
                    break
            await asyncio.sleep(pause)
            pause = min(pause * 2, self.timing.max_pause)

    async def _try_connection(self) -> bool:
        self._close_upstream()
        loop = asyncio.get_running_loop()
        port = self.server_port or self.port
        found = await loop.getaddrinfo(
            self.server, port, family=socket.AF_INET, type=socket.SOCK_DGRAM
        )
        address = found[0][4][0]
        if (
            not self.allow_private_server
            and not ipaddress.ip_address(address).is_global
        ):
            _LOGGER.warning("The server name leads to the local network, not to Gecko")
            raise OSError("local address")
        self._probe = loop.create_future()
        self._upstream, _ = await loop.create_datagram_endpoint(
            lambda: _Protocol(lambda data, _addr: self._from_server(data)),
            remote_addr=(address, port),
        )
        self._registered = self.box_ok and self.state.hello is not None
        if self._registered:
            self._say_hello()
        else:
            self._upstream.sendto(PING)
        try:
            async with asyncio.timeout(self.timing.probe):
                await self._probe
        except TimeoutError:
            self._close_upstream()
            return False
        finally:
            self._probe = None
        return True

    def _close_upstream(self) -> None:
        if self._upstream is not None:
            self._upstream.close()
            self._upstream = None

    async def _stop_upstream(self) -> None:
        if self._task is not None:
            self._task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._task
            self._task = None
        for handle in self._pending.values():
            handle.cancel()
        self._pending.clear()
        self._unanswered.clear()
        if self._own_ping is not None:
            self._own_ping.cancel()
            self._own_ping = None
        self._close_upstream()
        self.server_ok = False

    def _set_server_ok(self, ok: bool) -> None:
        if self.server_ok != ok:
            self.server_ok = ok
            self.changed()
