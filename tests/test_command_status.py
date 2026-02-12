"""Tests for /chamber-status command handler."""

import pytest

from chamber_slack.chamber_client import ChamberClient
from chamber_slack.commands.status import handle_status


@pytest.fixture
def chamber_client():
    return ChamberClient("https://api.usechamber.io", "test")


@pytest.mark.asyncio
async def test_status_overview(mock_ack, mock_respond, chamber_client):
    command = {"text": ""}
    await handle_status(mock_ack, mock_respond, command, chamber_client)

    assert len(mock_ack.calls) == 1
    assert len(mock_respond.responses) == 1
    blocks = mock_respond.responses[0]["blocks"]
    assert blocks[0]["type"] == "header"
    assert "GPU" in blocks[0]["text"]["text"]


@pytest.mark.asyncio
async def test_status_detail(mock_ack, mock_respond, chamber_client):
    command = {"text": "detail"}
    await handle_status(mock_ack, mock_respond, command, chamber_client)

    blocks = mock_respond.responses[0]["blocks"]
    text = str(blocks)
    assert "Health" in text


@pytest.mark.asyncio
async def test_status_cluster_filter(mock_ack, mock_respond, chamber_client):
    command = {"text": "prod"}
    await handle_status(mock_ack, mock_respond, command, chamber_client)

    blocks = mock_respond.responses[0]["blocks"]
    text = str(blocks)
    assert "prod" in text


@pytest.mark.asyncio
async def test_status_cluster_not_found(mock_ack, mock_respond, chamber_client):
    command = {"text": "nonexistent-xyz"}
    await handle_status(mock_ack, mock_respond, command, chamber_client)

    blocks = mock_respond.responses[0]["blocks"]
    text = str(blocks)
    assert "Error" in text or "No cluster" in text
