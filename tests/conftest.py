import socket

import pytest


@pytest.fixture(autouse=True)
def block_network_connections(monkeypatch):
    """Keep the unit suite independent of external services."""
    def deny_connection(*args, **kwargs):
        raise AssertionError("Network connections are disabled in unit tests")

    monkeypatch.setattr(socket.socket, "connect", deny_connection)
    monkeypatch.setattr(socket.socket, "connect_ex", deny_connection)
