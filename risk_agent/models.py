"""风险智能体核心数据模型。"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime
from enum import Enum
from typing import Any


class RiskLevel(str, Enum):
    LOW = "低"
    MEDIUM = "中"
    HIGH = "高"
    CRITICAL = "严重"


class TaskStatus(str, Enum):
    NOT_STARTED = "未开始"
    IN_PROGRESS = "进行中"
    BLOCKED = "阻塞"
    DONE = "已完成"
    FAILED_ACCEPTANCE = "验收失败"


class EventType(str, Enum):
    RISK_ESCALATION = "风险升级"
    RISK_DETECTED = "风险识别"
    RISK_UPDATED = "风险更新"


@dataclass
class AcceptanceRecord:
    task_id: str
    passed: bool
    checked_at: date


@dataclass
class Task:
    id: str
    name: str
    owner: str
    planned_start: date
    planned_end: date
    actual_end: date | None
    status: TaskStatus
    estimated_hours: float
    consumed_hours: float
    is_critical_path: bool = False
    depends_on: list[str] = field(default_factory=list)


@dataclass
class ResourceLoad:
    member_id: str
    member_name: str
    capacity_hours: float
    allocated_hours: float


@dataclass
class Milestone:
    id: str
    name: str
    planned_date: date
    completion_probability: float  # 0.0 ~ 1.0


@dataclass
class BurnDownPoint:
    date: date
    remaining_work: float
    baseline_remaining: float


@dataclass
class RequirementChangeSnapshot:
    date: date
    new_count: int
    changed_count: int
    deleted_count: int


@dataclass
class DefectSnapshot:
    date: date
    open_count: int
    new_count: int
    resolved_count: int


@dataclass
class RiskAgentInput:
    """风险智能体输入：项目计划、实际进度与运行态指标。"""

    project_id: str
    as_of: datetime
    tasks: list[Task]
    resources: list[ResourceLoad]
    milestones: list[Milestone]
    burn_down_series: list[BurnDownPoint]
    requirement_changes: list[RequirementChangeSnapshot]
    defect_snapshots: list[DefectSnapshot]
    acceptance_records: list[AcceptanceRecord]
    dependency_completion_rate: float  # 0.0 ~ 1.0
    historical_risks: list[RiskItem] = field(default_factory=list)


@dataclass
class DetectionSignal:
    """规则层或趋势层输出的原始检测信号。"""

    code: str
    category: str
    title: str
    description: str
    severity_score: float  # 0.0 ~ 1.0
    evidence: dict[str, Any] = field(default_factory=dict)
    related_task_ids: list[str] = field(default_factory=list)
    related_owners: list[str] = field(default_factory=list)


@dataclass
class RiskItem:
    """风险登记册条目。"""

    id: str
    title: str
    description: str
    level: RiskLevel
    probability: float
    impact: float
    source: str
    category: str
    status: str = "开放"
    owner_suggestion: str = ""
    mitigation_suggestion: str = ""
    impact_analysis: str = ""
    related_task_ids: list[str] = field(default_factory=list)
    detected_at: datetime = field(default_factory=datetime.now)
    signals: list[DetectionSignal] = field(default_factory=list)


@dataclass
class RiskAlert:
    """预警通知。"""

    risk_id: str
    level: RiskLevel
    title: str
    message: str
    notify_targets: list[str] = field(default_factory=list)


@dataclass
class AgentEvent:
    """向编排层/调度智能体发送的结构化事件。"""

    event_type: EventType
    project_id: str
    triggered_at: datetime
    source_agent: str
    risk_ids: list[str]
    summary: str
    payload: dict[str, Any] = field(default_factory=dict)


@dataclass
class RiskAgentOutput:
    """风险智能体完整输出。"""

    project_id: str
    evaluated_at: datetime
    risk_register: list[RiskItem]
    alerts: list[RiskAlert]
    events: list[AgentEvent]
    health_score: float  # 0~100，越高越健康
    summary: str = ""
