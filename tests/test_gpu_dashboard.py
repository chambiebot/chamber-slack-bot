"""Tests for GPU utilization dashboard."""

import pytest
import pytest_asyncio

from chamber_slack.chamber_client import ChamberClient, CostMetrics, GPUUtilization
from chamber_slack.dashboards.gpu_dashboard import (
    GPUDashboardGenerator,
    _ascii_bar,
    _emoji_bar,
    _sparkline,
    build_cluster_utilization_chart,
    build_cost_mini_chart,
    build_fleet_summary_blocks,
    build_gpu_type_breakdown,
)


# --- Helper Functions ---


class TestEmojiBar:
    def test_zero_percent(self):
        bar = _emoji_bar(0, length=5)
        assert ":white_large_square:" in bar
        assert ":red_square:" not in bar or bar.count(":red_square:") == 0

    def test_hundred_percent(self):
        bar = _emoji_bar(100, length=5)
        assert ":large_green_square:" in bar
        assert ":white_large_square:" not in bar

    def test_fifty_percent_uses_red(self):
        bar = _emoji_bar(50, length=10)
        assert ":red_square:" in bar
        assert ":white_large_square:" in bar

    def test_seventy_five_uses_yellow(self):
        bar = _emoji_bar(75, length=10)
        assert ":large_yellow_square:" in bar

    def test_ninety_five_uses_green(self):
        bar = _emoji_bar(95, length=10)
        assert ":large_green_square:" in bar

    def test_over_hundred_capped(self):
        bar = _emoji_bar(150, length=5)
        assert ":white_large_square:" not in bar

    def test_length_parameter(self):
        bar_short = _emoji_bar(50, length=4)
        bar_long = _emoji_bar(50, length=8)
        assert len(bar_short) < len(bar_long)


class TestAsciiBar:
    def test_zero_percent(self):
        bar = _ascii_bar(0, length=10)
        assert "\u2591" in bar  # empty char
        assert "0.0%" in bar

    def test_hundred_percent(self):
        bar = _ascii_bar(100, length=10)
        assert "\u2588" in bar  # full char
        assert "100.0%" in bar

    def test_includes_percentage(self):
        bar = _ascii_bar(42.5, length=10)
        assert "42.5%" in bar

    def test_backtick_wrapped(self):
        bar = _ascii_bar(50, length=10)
        assert bar.startswith("`")


class TestSparkline:
    def test_empty_values(self):
        assert _sparkline([]) == ""

    def test_constant_values(self):
        result = _sparkline([5, 5, 5, 5])
        assert len(result) > 0
        assert result.startswith("`")
        assert result.endswith("`")

    def test_ascending_values(self):
        result = _sparkline([1, 2, 3, 4, 5])
        assert len(result) > 0

    def test_respects_length(self):
        result = _sparkline([1, 2, 3, 4, 5, 6, 7, 8, 9, 10], length=5)
        # 5 chars + 2 backticks = 7
        assert len(result) == 7


# --- Block Builders ---


def _make_cluster(name, total, alloc, util, idle, gpu_type="A100"):
    return GPUUtilization(
        cluster_name=name,
        total_gpus=total,
        allocated_gpus=alloc,
        utilized_gpus=util,
        utilization_percent=(util / alloc * 100) if alloc else 0,
        idle_gpus=idle,
        gpu_type=gpu_type,
    )


@pytest.fixture
def sample_clusters():
    return [
        _make_cluster("prod-us-west-2", 64, 56, 48, 8, "H100"),
        _make_cluster("train-us-east-1", 128, 112, 108, 4, "A100"),
        _make_cluster("dev-eu-west-1", 16, 4, 3, 1, "A100"),
    ]


@pytest.fixture
def sample_cost():
    return CostMetrics(
        current_spend=47_850.0,
        budget=60_000.0,
        budget_used_percent=79.75,
        forecast_month_end=58_200.0,
        cost_per_gpu_hour=3.50,
        total_gpu_hours=13_671,
        daily_spend=1_595.0,
        spend_trend="increasing",
    )


class TestBuildClusterUtilizationChart:
    def test_returns_blocks_per_cluster(self, sample_clusters):
        blocks = build_cluster_utilization_chart(sample_clusters)
        assert len(blocks) == 3

    def test_blocks_are_section_type(self, sample_clusters):
        blocks = build_cluster_utilization_chart(sample_clusters)
        for b in blocks:
            assert b["type"] == "section"

    def test_includes_cluster_name(self, sample_clusters):
        blocks = build_cluster_utilization_chart(sample_clusters)
        texts = [b["text"]["text"] for b in blocks]
        assert any("prod-us-west-2" in t for t in texts)
        assert any("train-us-east-1" in t for t in texts)

    def test_idle_warning_shown(self, sample_clusters):
        blocks = build_cluster_utilization_chart(sample_clusters)
        prod_block = blocks[0]
        assert ":warning:" in prod_block["text"]["text"]

    def test_no_idle_warning_when_zero(self):
        clusters = [_make_cluster("clean", 16, 16, 16, 0)]
        blocks = build_cluster_utilization_chart(clusters)
        assert ":warning:" not in blocks[0]["text"]["text"]


class TestBuildFleetSummaryBlocks:
    def test_returns_three_blocks(self, sample_clusters):
        blocks = build_fleet_summary_blocks(sample_clusters)
        assert len(blocks) == 3

    def test_total_gpus_correct(self, sample_clusters):
        blocks = build_fleet_summary_blocks(sample_clusters)
        fields = blocks[1]["fields"]
        total_field = fields[0]
        assert "208" in total_field["text"]  # 64+128+16

    def test_idle_warning_with_many_idle(self, sample_clusters):
        blocks = build_fleet_summary_blocks(sample_clusters)
        fields = blocks[1]["fields"]
        idle_field = fields[3]
        assert ":warning:" in idle_field["text"]  # 8+4+1 = 13 > 5

    def test_no_idle_warning_with_few(self):
        clusters = [_make_cluster("small", 10, 10, 9, 1)]
        blocks = build_fleet_summary_blocks(clusters)
        idle_field = blocks[1]["fields"][3]
        assert ":warning:" not in idle_field["text"]


class TestBuildGPUTypeBreakdown:
    def test_groups_by_type(self, sample_clusters):
        blocks = build_gpu_type_breakdown(sample_clusters)
        assert len(blocks) == 1
        text = blocks[0]["text"]["text"]
        assert "H100" in text
        assert "A100" in text

    def test_single_type(self):
        clusters = [_make_cluster("c1", 64, 64, 60, 4, "H100")]
        blocks = build_gpu_type_breakdown(clusters)
        text = blocks[0]["text"]["text"]
        assert "H100" in text
        assert "A100" not in text


class TestBuildCostMiniChart:
    def test_returns_one_block(self, sample_cost):
        blocks = build_cost_mini_chart(sample_cost)
        assert len(blocks) == 1

    def test_includes_spend(self, sample_cost):
        blocks = build_cost_mini_chart(sample_cost)
        text = blocks[0]["text"]["text"]
        assert "$47,850" in text
        assert "$60,000" in text

    def test_green_under_80(self, sample_cost):
        blocks = build_cost_mini_chart(sample_cost)
        text = blocks[0]["text"]["text"]
        assert ":large_green_circle:" in text

    def test_yellow_at_85(self):
        cost = CostMetrics(
            current_spend=51_000,
            budget=60_000,
            budget_used_percent=85.0,
            forecast_month_end=62_000,
            cost_per_gpu_hour=3.50,
            total_gpu_hours=14_000,
        )
        blocks = build_cost_mini_chart(cost)
        assert ":large_yellow_circle:" in blocks[0]["text"]["text"]

    def test_red_at_95(self):
        cost = CostMetrics(
            current_spend=57_000,
            budget=60_000,
            budget_used_percent=95.0,
            forecast_month_end=70_000,
            cost_per_gpu_hour=3.50,
            total_gpu_hours=16_000,
        )
        blocks = build_cost_mini_chart(cost)
        assert ":red_circle:" in blocks[0]["text"]["text"]


# --- GPUDashboardGenerator ---


class TestGPUDashboardGenerator:
    @pytest.mark.asyncio
    async def test_generate_returns_blocks(self, chamber_client):
        gen = GPUDashboardGenerator(chamber_client)
        blocks = await gen.generate()
        assert isinstance(blocks, list)
        assert len(blocks) > 5

    @pytest.mark.asyncio
    async def test_generate_has_header(self, chamber_client):
        gen = GPUDashboardGenerator(chamber_client)
        blocks = await gen.generate()
        header = blocks[0]
        assert header["type"] == "header"
        assert "Dashboard" in header["text"]["text"]

    @pytest.mark.asyncio
    async def test_generate_has_footer(self, chamber_client):
        gen = GPUDashboardGenerator(chamber_client)
        blocks = await gen.generate()
        footer = blocks[-1]
        assert footer["type"] == "context"
        assert "usechamber.io" in footer["elements"][0]["text"]

    @pytest.mark.asyncio
    async def test_generate_for_cluster_found(self, chamber_client):
        gen = GPUDashboardGenerator(chamber_client)
        blocks = await gen.generate_for_cluster("prod")
        assert len(blocks) >= 2
        assert blocks[0]["type"] == "header"

    @pytest.mark.asyncio
    async def test_generate_for_cluster_not_found(self, chamber_client):
        gen = GPUDashboardGenerator(chamber_client)
        blocks = await gen.generate_for_cluster("nonexistent")
        assert len(blocks) == 1
        assert ":x:" in blocks[0]["text"]["text"]
