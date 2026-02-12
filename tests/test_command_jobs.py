"""Tests for /chamber-jobs command handler."""

import pytest

from chamber_slack.chamber_client import ChamberClient
from chamber_slack.commands.jobs import handle_jobs


@pytest.fixture
def chamber_client():
    return ChamberClient("https://api.usechamber.io", "test")


@pytest.mark.asyncio
async def test_jobs_default(mock_ack, mock_respond, chamber_client):
    command = {"text": ""}
    await handle_jobs(mock_ack, mock_respond, command, chamber_client)

    assert len(mock_ack.calls) == 1
    blocks = mock_respond.responses[0]["blocks"]
    assert blocks[0]["type"] == "header"


@pytest.mark.asyncio
async def test_jobs_all(mock_ack, mock_respond, chamber_client):
    command = {"text": "all"}
    await handle_jobs(mock_ack, mock_respond, command, chamber_client)

    blocks = mock_respond.responses[0]["blocks"]
    text = str(blocks)
    # Should include completed/failed jobs too
    assert len(blocks) > 2


@pytest.mark.asyncio
async def test_jobs_by_user(mock_ack, mock_respond, chamber_client):
    command = {"text": "user ml-team"}
    await handle_jobs(mock_ack, mock_respond, command, chamber_client)

    blocks = mock_respond.responses[0]["blocks"]
    text = str(blocks)
    assert "ml-team" in text


@pytest.mark.asyncio
async def test_jobs_by_user_not_found(mock_ack, mock_respond, chamber_client):
    command = {"text": "user nonexistent-team"}
    await handle_jobs(mock_ack, mock_respond, command, chamber_client)

    blocks = mock_respond.responses[0]["blocks"]
    text = str(blocks)
    assert "No jobs found" in text or "Error" in text


@pytest.mark.asyncio
async def test_jobs_by_cluster(mock_ack, mock_respond, chamber_client):
    command = {"text": "cluster prod-us-west-2"}
    await handle_jobs(mock_ack, mock_respond, command, chamber_client)

    blocks = mock_respond.responses[0]["blocks"]
    text = str(blocks)
    assert "prod-us-west-2" in text


@pytest.mark.asyncio
async def test_jobs_detail_by_id(mock_ack, mock_respond, chamber_client):
    command = {"text": "job_001"}
    await handle_jobs(mock_ack, mock_respond, command, chamber_client)

    blocks = mock_respond.responses[0]["blocks"]
    text = str(blocks)
    assert "job_001" in text


@pytest.mark.asyncio
async def test_jobs_detail_not_found(mock_ack, mock_respond, chamber_client):
    command = {"text": "nonexistent_job"}
    await handle_jobs(mock_ack, mock_respond, command, chamber_client)

    blocks = mock_respond.responses[0]["blocks"]
    text = str(blocks)
    assert "not found" in text.lower() or "Error" in text
