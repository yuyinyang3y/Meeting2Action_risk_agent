"""风险智能体：规则检测 + 趋势分析 + LLM 解释 三段式实现。"""

from __future__ import annotations

import uuid
from datetime import datetime

from .config import DEFAULT_THRESHOLDS, RiskThresholds
from .event_bus import EventBus
from .llm_explainer import BaseExplainer, LLMExplainer, TemplateExplainer
from .models import (
    AgentEvent,
    EventType,
    RiskAgentInput,
    RiskAgentOutput,
    RiskAlert,
    RiskItem,
    RiskLevel,
)
from .rule_engine import RuleEngine
from .trend_analyzer import TrendAnalyzer


class RiskAgent:
    """
    风险智能体

    职责：持续监控项目执行偏差与异常，识别潜在风险并发出预警。
    结构：规则检测层 -> 趋势分析层 -> LLM 解释层 -> 事件发布
    """

    AGENT_NAME = "risk_agent"

    def __init__(
        self,
        thresholds: RiskThresholds | None = None,
        explainer: BaseExplainer | None = None,
        event_bus: EventBus | None = None,
        use_llm: bool = False,
        llm_client=None,
    ) -> None:
        self.thresholds = thresholds or DEFAULT_THRESHOLDS
        self.rule_engine = RuleEngine(self.thresholds)
        self.trend_analyzer = TrendAnalyzer(self.thresholds)
        self.event_bus = event_bus or EventBus()

        if explainer is not None:
            self.explainer = explainer
        elif use_llm and llm_client is not None:
            self.explainer = LLMExplainer(llm_client)
        else:
            self.explainer = TemplateExplainer()

    def evaluate(self, data: RiskAgentInput) -> RiskAgentOutput:
        """执行完整风险评估流程。"""
        rule_signals = self.rule_engine.detect(data)
        trend_signals = self.trend_analyzer.analyze(data)
        all_signals = rule_signals + trend_signals

        risk_register = self.explainer.explain(all_signals, data.project_id)
        risk_register = self._merge_with_history(risk_register, data.historical_risks)

        alerts = self._build_alerts(risk_register)
        events = self._build_events(data, risk_register)
        health_score = self._calc_health_score(risk_register)
        summary = self._build_summary(risk_register, health_score)

        for event in events:
            self.event_bus.publish(event)

        return RiskAgentOutput(
            project_id=data.project_id,
            evaluated_at=data.as_of,
            risk_register=risk_register,
            alerts=alerts,
            events=events,
            health_score=health_score,
            summary=summary,
        )

    def _merge_with_history(
        self, current: list[RiskItem], historical: list[RiskItem]
    ) -> list[RiskItem]:
        """保留仍开放的历史风险，避免重复登记相同类别风险。"""
        open_historical = [r for r in historical if r.status == "开放"]
        current_categories = {r.category for r in current}
        merged = list(current)

        for old in open_historical:
            if old.category not in current_categories:
                merged.append(old)
        return merged

    def _build_alerts(self, risks: list[RiskItem]) -> list[RiskAlert]:
        alerts: list[RiskAlert] = []
        for risk in risks:
            if risk.level in {RiskLevel.MEDIUM, RiskLevel.HIGH, RiskLevel.CRITICAL}:
                targets = [risk.owner_suggestion] if risk.owner_suggestion else ["项目经理"]
                alerts.append(
                    RiskAlert(
                        risk_id=risk.id,
                        level=risk.level,
                        title=f"[{risk.level.value}风险] {risk.title}",
                        message=f"{risk.description} 建议：{risk.mitigation_suggestion}",
                        notify_targets=targets,
                    )
                )
        return alerts

    def _build_events(self, data: RiskAgentInput, risks: list[RiskItem]) -> list[AgentEvent]:
        events: list[AgentEvent] = []
        escalation_levels = {RiskLevel.HIGH, RiskLevel.CRITICAL}

        escalated = [r for r in risks if r.level in escalation_levels]
        if escalated:
            events.append(
                AgentEvent(
                    event_type=EventType.RISK_ESCALATION,
                    project_id=data.project_id,
                    triggered_at=data.as_of,
                    source_agent=self.AGENT_NAME,
                    risk_ids=[r.id for r in escalated],
                    summary=(
                        f"检测到 {len(escalated)} 项高/严重风险，"
                        "请调度智能体重新计算工期、调整资源或修正优先级。"
                    ),
                    payload={
                        "target_agent": "scheduler_agent",
                        "action": "replan",
                        "risk_categories": list({r.category for r in escalated}),
                        "related_task_ids": list(
                            {tid for r in escalated for tid in r.related_task_ids}
                        ),
                    },
                )
            )

        if risks:
            events.append(
                AgentEvent(
                    event_type=EventType.RISK_DETECTED,
                    project_id=data.project_id,
                    triggered_at=data.as_of,
                    source_agent=self.AGENT_NAME,
                    risk_ids=[r.id for r in risks],
                    summary=f"本次共识别 {len(risks)} 项风险。",
                    payload={"health_score": self._calc_health_score(risks)},
                )
            )

        return events

    @staticmethod
    def _calc_health_score(risks: list[RiskItem]) -> float:
        if not risks:
            return 100.0

        weights = {
            RiskLevel.LOW: 5,
            RiskLevel.MEDIUM: 15,
            RiskLevel.HIGH: 30,
            RiskLevel.CRITICAL: 45,
        }
        penalty = sum(weights[r.level] for r in risks)
        return max(0.0, 100.0 - penalty)

    @staticmethod
    def _build_summary(risks: list[RiskItem], health_score: float) -> str:
        if not risks:
            return "当前未检测到显著风险，项目健康度良好。"

        by_level: dict[RiskLevel, int] = {}
        for risk in risks:
            by_level[risk.level] = by_level.get(risk.level, 0) + 1

        parts = [f"{level.value}{count}项" for level, count in by_level.items()]
        return f"项目健康度 {health_score:.0f}/100，识别风险：{'、'.join(parts)}。"


def build_risk_id() -> str:
    return str(uuid.uuid4())[:8]
