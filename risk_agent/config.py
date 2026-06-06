"""风险检测阈值与权重配置。"""

from dataclasses import dataclass


@dataclass(frozen=True)
class RiskThresholds:
    # 规则检测
    critical_path_delay_days: int = 2
    resource_utilization_limit: float = 0.85
    consecutive_acceptance_failures: int = 3
    blocked_task_alert_count: int = 1
    dependency_completion_rate_min: float = 0.70
    milestone_probability_min: float = 0.60

    # 趋势分析
    burn_down_lag_ratio: float = 0.15  # 实际剩余量高于基线 15%
    burn_down_min_points: int = 3
    requirement_spike_ratio: float = 1.5  # 新增率相对均值上升 50%
    defect_burst_ratio: float = 2.0  # 缺陷新增相对均值翻倍
    trend_window_days: int = 7

    # 风险等级
    medium_score: float = 0.45
    high_score: float = 0.65
    critical_score: float = 0.80
    escalation_levels: tuple[str, ...] = ("高", "严重")


DEFAULT_THRESHOLDS = RiskThresholds()
