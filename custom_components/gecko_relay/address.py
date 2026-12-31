"""Which addresses this computer has and uses."""

import socket


def is_on_this_computer(address: str) -> bool:
    """Tell if this computer has the address."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        try:
            sock.bind((address, 0))
        except OSError:
            return False
    return True


def address_toward(other: str) -> str | None:
    """Return the address this computer uses toward another. Sends nothing."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        try:
            sock.connect((other, 9))
        except OSError:
            return None
        return sock.getsockname()[0]
