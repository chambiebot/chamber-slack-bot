"""Shared test fixtures for Chamber Slack Bot."""

import os
import tempfile

import pytest
import pytest_asyncio

from chamber_slack.alerts.config import AlertConfig
from chamber_slack.chamber_client import ChamberClient


@pytest.fixture
def chamber_client():
    """Create a ChamberClient with mock data."""
    return ChamberClient(api_url="https://api.usechamber.io", api_key="test-key")


@pytest_asyncio.fixture
async def alert_config():
    """Create a temporary AlertConfig backed by a temp SQLite file."""
    fd, path = tempfile.mkstemp(suffix=".db")
    os.close(fd)

    config = AlertConfig(path)
    await config.initialize()

    yield config

    os.unlink(path)


@pytest.fixture
def mock_ack():
    """Return an async callable that records whether it was called."""
    calls = []

    async def _ack():
        calls.append(True)

    _ack.calls = calls
    return _ack


@pytest.fixture
def mock_respond():
    """Return an async callable that captures responses."""
    responses = []

    async def _respond(text=None, blocks=None):
        responses.append({"text": text, "blocks": blocks})

    _respond.responses = responses
    return _respond
