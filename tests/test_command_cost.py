"""Tests for /chamber-cost command handler."""

import pytest

from chamber_slack.chamber_client import ChamberClient
from chamber_slack.commands.cost import handle_cost


@pytest.fixture
def chamber_client():
    return ChamberClient("https://api.usechamber.io", "test")


@pytest.mark.asyncio
async def test_cost_overview(mock_ack, mock_respond, chamber_client):
    command = {"text": ""}
    await handle_cost(mock_ack, mock_respond, command, chamber_client)

    assert len(mock_ack.calls) == 1
    blocks = mock_respond.responses[0]["blocks"]
    assert blocks[0]["type"] == "header"
    text = str(blocks)
    assert "Cost" in text


@pytest.mark.asyncio
async def test_cost_breakdown(mock_ack, mock_respond, chamber_client):
    command = {"text": "breakdown"}
    await handle_cost(mock_ack, mock_respond, command, chamber_client)

    blocks = mock_respond.responses[0]["blocks"]
    text = str(blocks)
    assert "Breakdown" in text
    assert "prod" in text or "ml-team" in text
