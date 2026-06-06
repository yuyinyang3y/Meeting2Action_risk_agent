"""趋势分析层：发现潜在风险模式。"""

from __future__ import annotations

from statistics import mean

from .config import RiskThresholds
from .models import BurnDownPoint, DefectSnapshot, DetectionSignal, RequirementChangeSnapshot, RiskAgentInput


class TrendAnalyzer:
    """基于时间序列的趋势与模式识别。"""

    def __init__(self, thresholds: RiskThresholds | None = None) -> None:
        self.thresholds = thresholds or RiskThresholds()

    def analyze(self, data: RiskAgentInput) -> list[DetectionSignal]:
        signals: list[DetectionSignal] = []
        signals.extend(self._analyze_burn_down(data.burn_down_series))
        signals.extend(self._analyze_requirement_changes(data.requirement_changes))
        signals.extend(self._analyze_defect_burst(data.defect_snapshots))
        return signals

    def _analyze_burn_down(self, series: list[BurnDownPoint]) -> list[DetectionSignal]:
        min_points = self.thresholds.burn_down_min_points
        if len(series) < min_points:
            return []

        recent = sorted(series, key=lambda p: p.date)[-min_points:]
        lag_ratios = [
            (p.remaining_work - p.baseline_remaining) / max(p.baseline_remaining, 1e-6)
            for p in recent
        ]
        avg_lag = mean(lag_ratios)

        if avg_lag <= self.thresholds.burn_down_lag_ratio:
            return []

        score = min(1.0, 0.35 + avg_lag)
        return [
            DetectionSignal(
                code="TREND_BURN_DOWN_LAG",
                category="燃尽趋势",
                title="燃尽速度持续低于基线",
                description=(
                    f"最近 {min_points} 个观测点平均剩余工作量高于基线 "
                    f"{avg_lag:.0%}，进度存在系统性滞后风险。"
                ),
                severity_score=score,
                evidence={
                    "avg_lag_ratio": round(avg_lag, 3),
                    "observation_points": min_points,
                    "latest_date": str(recent[-1].date),
                },
            )
        ]

    def _analyze_requirement_changes(
        self, snapshots: list[RequirementChangeSnapshot]
    ) -> list[DetectionSignal]:
        if len(snapshots) < 2:
            return []

        ordered = sorted(snapshots, key=lambda s: s.date)
        new_rates = [s.new_count + s.changed_count for s in ordered]
        baseline = mean(new_rates[:-1]) if len(new_rates) > 1 else new_rates[0]
        latest = new_rates[-1]

        if baseline <= 0:
            return []

        spike_ratio = latest / baseline
        if spike_ratio < self.thresholds.requirement_spike_ratio:
            return []

        score = min(1.0, 0.4 + (spike_ratio - 1) / 3)
        return [
            DetectionSignal(
                code="TREND_REQUIREMENT_SPIKE",
                category="需求变更",
                title="需求新增/变更频率快速上升",
                description=(
                    f"近期变更强度为历史均值的 {spike_ratio:.1f} 倍，"
                    "可能引发范围蔓延与排期波动。"
                ),
                severity_score=score,
                evidence={
                    "latest_change_intensity": latest,
                    "baseline_intensity": round(baseline, 2),
                    "spike_ratio": round(spike_ratio, 2),
                },
            )
        ]

    def _analyze_defect_burst(self, snapshots: list[DefectSnapshot]) -> list[DetectionSignal]:
        if len(snapshots) < 2:
            return []

        ordered = sorted(snapshots, key=lambda s: s.date)
        new_counts = [s.new_count for s in ordered]
        baseline = mean(new_counts[:-1]) if len(new_counts) > 1 else new_counts[0]
        latest = new_counts[-1]

        if baseline <= 0 and latest <= 0:
            return []

        effective_baseline = max(baseline, 0.5)
        burst_ratio = latest / effective_baseline
        if burst_ratio < self.thresholds.defect_burst_ratio:
            return []

        open_count = ordered[-1].open_count
        score = min(1.0, 0.45 + burst_ratio / 5)
        return [
            DetectionSignal(
                code="TREND_DEFECT_BURST",
                category="缺陷爆发",
                title="缺陷新增量集中爆发",
                description=(
                    f"最新周期新增缺陷 {latest} 个，为历史均值的 {burst_ratio:.1f} 倍；"
                    f"当前未关闭缺陷 {open_count} 个。"
                ),
                severity_score=score,
                evidence={
                    "latest_new_defects": latest,
                    "baseline_new_defects": round(baseline, 2),
                    "open_defects": open_count,
                    "burst_ratio": round(burst_ratio, 2),
                },
            )
        ]
