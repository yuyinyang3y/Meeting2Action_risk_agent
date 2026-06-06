"""规则检测层：识别明确异常。"""

from __future__ import annotations

from datetime import date

from .config import RiskThresholds
from .models import DetectionSignal, RiskAgentInput, TaskStatus


class RuleEngine:
    """基于阈值的确定性风险规则检测。"""

    def __init__(self, thresholds: RiskThresholds | None = None) -> None:
        self.thresholds = thresholds or RiskThresholds()

    def detect(self, data: RiskAgentInput) -> list[DetectionSignal]:
        signals: list[DetectionSignal] = []
        today = data.as_of.date()

        signals.extend(self._check_critical_path_delay(data.tasks, today))
        signals.extend(self._check_resource_overload(data.resources))
        signals.extend(self._check_blocked_tasks(data.tasks))
        signals.extend(self._check_acceptance_failures(data.acceptance_records))
        signals.extend(self._check_dependency_completion(data.dependency_completion_rate))
        signals.extend(self._check_milestone_probability(data.milestones))

        return signals

    def _check_critical_path_delay(self, tasks, today: date) -> list[DetectionSignal]:
        signals: list[DetectionSignal] = []
        threshold = self.thresholds.critical_path_delay_days

        for task in tasks:
            if not task.is_critical_path or task.status == TaskStatus.DONE:
                continue

            delay_days = 0
            if task.status in {TaskStatus.IN_PROGRESS, TaskStatus.BLOCKED, TaskStatus.NOT_STARTED}:
                if today > task.planned_end:
                    delay_days = (today - task.planned_end).days
            elif task.actual_end and task.actual_end > task.planned_end:
                delay_days = (task.actual_end - task.planned_end).days

            if delay_days >= threshold:
                score = min(1.0, 0.5 + delay_days / (threshold * 4))
                signals.append(
                    DetectionSignal(
                        code="RULE_CRITICAL_PATH_DELAY",
                        category="进度滞后",
                        title=f"关键路径任务「{task.name}」延期 {delay_days} 天",
                        description=(
                            f"任务 {task.id} 计划结束 {task.planned_end}，"
                            f"当前延期 {delay_days} 天，超过阈值 {threshold} 天。"
                        ),
                        severity_score=score,
                        evidence={"delay_days": delay_days, "planned_end": str(task.planned_end)},
                        related_task_ids=[task.id],
                        related_owners=[task.owner],
                    )
                )
        return signals

    def _check_resource_overload(self, resources) -> list[DetectionSignal]:
        signals: list[DetectionSignal] = []
        limit = self.thresholds.resource_utilization_limit

        for res in resources:
            if res.capacity_hours <= 0:
                continue
            utilization = res.allocated_hours / res.capacity_hours
            if utilization > limit:
                score = min(1.0, 0.4 + (utilization - limit) / (1 - limit + 1e-6))
                signals.append(
                    DetectionSignal(
                        code="RULE_RESOURCE_OVERLOAD",
                        category="资源过载",
                        title=f"成员「{res.member_name}」资源占用率 {utilization:.0%}",
                        description=(
                            f"已分配 {res.allocated_hours:.1f}h / "
                            f"容量 {res.capacity_hours:.1f}h，超过上限 {limit:.0%}。"
                        ),
                        severity_score=score,
                        evidence={
                            "utilization": round(utilization, 3),
                            "allocated_hours": res.allocated_hours,
                            "capacity_hours": res.capacity_hours,
                        },
                        related_owners=[res.member_id],
                    )
                )
        return signals

    def _check_blocked_tasks(self, tasks) -> list[DetectionSignal]:
        blocked = [t for t in tasks if t.status == TaskStatus.BLOCKED]
        if len(blocked) < self.thresholds.blocked_task_alert_count:
            return []

        critical_blocked = [t for t in blocked if t.is_critical_path]
        score = 0.55 if critical_blocked else 0.45
        return [
            DetectionSignal(
                code="RULE_TASK_BLOCKED",
                category="关键任务阻塞",
                title=f"存在 {len(blocked)} 个阻塞任务（关键路径 {len(critical_blocked)} 个）",
                description="阻塞任务可能导致下游依赖无法推进，需尽快解除阻塞。",
                severity_score=score,
                evidence={"blocked_count": len(blocked), "critical_blocked_count": len(critical_blocked)},
                related_task_ids=[t.id for t in blocked],
                related_owners=list({t.owner for t in blocked}),
            )
        ]

    def _check_acceptance_failures(self, records) -> list[DetectionSignal]:
        if not records:
            return []

        sorted_records = sorted(records, key=lambda r: r.checked_at, reverse=True)
        consecutive_failures = 0
        failed_tasks: list[str] = []

        for record in sorted_records:
            if record.passed:
                break
            consecutive_failures += 1
            failed_tasks.append(record.task_id)

        threshold = self.thresholds.consecutive_acceptance_failures
        if consecutive_failures < threshold:
            return []

        score = min(1.0, 0.5 + consecutive_failures / (threshold * 2))
        return [
            DetectionSignal(
                code="RULE_ACCEPTANCE_FAILURE_STREAK",
                category="验收失败",
                title=f"连续 {consecutive_failures} 次验收标准未通过",
                description="验收失败率上升，可能影响迭代交付质量与里程碑达成。",
                severity_score=score,
                evidence={"consecutive_failures": consecutive_failures, "task_ids": failed_tasks},
                related_task_ids=failed_tasks,
            )
        ]

    def _check_dependency_completion(self, rate: float) -> list[DetectionSignal]:
        minimum = self.thresholds.dependency_completion_rate_min
        if rate >= minimum:
            return []

        score = min(1.0, 0.4 + (minimum - rate) / minimum)
        return [
            DetectionSignal(
                code="RULE_LOW_DEPENDENCY_COMPLETION",
                category="依赖完成率",
                title=f"依赖任务完成率 {rate:.0%} 低于阈值 {minimum:.0%}",
                description="上游依赖未完成将阻塞后续任务启动，需协调优先完成依赖项。",
                severity_score=score,
                evidence={"completion_rate": rate, "threshold": minimum},
            )
        ]

    def _check_milestone_probability(self, milestones) -> list[DetectionSignal]:
        signals: list[DetectionSignal] = []
        minimum = self.thresholds.milestone_probability_min

        for milestone in milestones:
            if milestone.completion_probability >= minimum:
                continue
            gap = minimum - milestone.completion_probability
            score = min(1.0, 0.45 + gap / minimum)
            signals.append(
                DetectionSignal(
                    code="RULE_MILESTONE_RISK",
                    category="里程碑风险",
                    title=f"里程碑「{milestone.name}」达成概率 {milestone.completion_probability:.0%}",
                    description=(
                        f"计划日期 {milestone.planned_date}，"
                        f"当前预测达成概率低于 {minimum:.0%}。"
                    ),
                    severity_score=score,
                    evidence={
                        "milestone_id": milestone.id,
                        "planned_date": str(milestone.planned_date),
                        "probability": milestone.completion_probability,
                    },
                )
            )
        return signals
