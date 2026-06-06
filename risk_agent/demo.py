"""风险智能体演示：模拟 A 队（会易达）项目执行异常场景。"""

from __future__ import annotations

from datetime import date, datetime, timedelta

from risk_agent import (
    AcceptanceRecord,
    BurnDownPoint,
    DefectSnapshot,
    EventType,
    Milestone,
    RequirementChangeSnapshot,
    ResourceLoad,
    RiskAgent,
    RiskAgentInput,
    Task,
    TaskStatus,
)

# A 队人员分工（见项目计划）
MEMBER_LIN = "lin_yexiang"
MEMBER_MA = "ma_yukuo"
MEMBER_MENG = "meng_yazhou"
MEMBER_XIE = "xie_hua"


def build_demo_input() -> RiskAgentInput:
    """
    模拟第 10 周集成阶段：A 队应提交《产品最终版》，
    B 队同步集成 AI 智能体系统 v2.0。
    当前 A 队在 AI 驱动开发与验收环节出现多项偏差。
    """
    today = date(2026, 4, 20)  # 对应第 10 周
    as_of = datetime(2026, 4, 20, 18, 0, 0)

    tasks = [
        Task(
            id="T-001",
            name="撰写《商业计划书》",
            owner=MEMBER_LIN,
            planned_start=today - timedelta(days=28),
            planned_end=today - timedelta(days=14),
            actual_end=today - timedelta(days=12),
            status=TaskStatus.DONE,
            estimated_hours=32,
            consumed_hours=30,
            is_critical_path=False,
        ),
        Task(
            id="T-002",
            name="AI驱动开发（核心模块）",
            owner=MEMBER_MA,
            planned_start=today - timedelta(days=21),
            planned_end=today - timedelta(days=3),
            actual_end=None,
            status=TaskStatus.IN_PROGRESS,
            estimated_hours=80,
            consumed_hours=76,
            is_critical_path=True,
            depends_on=["T-001"],
        ),
        Task(
            id="T-003",
            name="AI驱动开发（联调与接口）",
            owner=MEMBER_MENG,
            planned_start=today - timedelta(days=14),
            planned_end=today + timedelta(days=2),
            actual_end=None,
            status=TaskStatus.BLOCKED,
            estimated_hours=48,
            consumed_hours=28,
            is_critical_path=True,
            depends_on=["T-002"],
        ),
        Task(
            id="T-004",
            name="AI原生运营",
            owner=MEMBER_XIE,
            planned_start=today - timedelta(days=10),
            planned_end=today + timedelta(days=7),
            actual_end=None,
            status=TaskStatus.IN_PROGRESS,
            estimated_hours=40,
            consumed_hours=26,
            is_critical_path=False,
            depends_on=["T-002"],
        ),
    ]

    resources = [
        ResourceLoad(MEMBER_LIN, "林业翔", capacity_hours=40, allocated_hours=32),
        ResourceLoad(MEMBER_MA, "马瑀阔", capacity_hours=40, allocated_hours=42),
        ResourceLoad(MEMBER_MENG, "蒙亚舟", capacity_hours=40, allocated_hours=46),
        ResourceLoad(MEMBER_XIE, "谢华", capacity_hours=40, allocated_hours=36),
    ]

    milestones = [
        Milestone(
            "M-W10",
            "第10周：产品最终版交付",
            planned_date=today + timedelta(days=3),
            completion_probability=0.48,
        ),
        Milestone(
            "M-W12",
            "第12周：二次路演",
            planned_date=today + timedelta(days=17),
            completion_probability=0.55,
        ),
    ]

    burn_down = []
    for i in range(5):
        d = today - timedelta(days=4 - i)
        baseline = 160 - i * 22
        actual = baseline + 10 + i * 4
        burn_down.append(BurnDownPoint(d, actual, baseline))

    requirement_changes = [
        RequirementChangeSnapshot(today - timedelta(days=21), 1, 1, 0),
        RequirementChangeSnapshot(today - timedelta(days=14), 2, 1, 0),
        RequirementChangeSnapshot(today - timedelta(days=7), 1, 2, 0),
        RequirementChangeSnapshot(today, 5, 3, 0),
    ]

    defects = [
        DefectSnapshot(today - timedelta(days=21), 2, 1, 1),
        DefectSnapshot(today - timedelta(days=14), 4, 2, 0),
        DefectSnapshot(today - timedelta(days=7), 6, 3, 1),
        DefectSnapshot(today, 11, 9, 4),
    ]

    acceptance = [
        AcceptanceRecord("T-003", False, today),
        AcceptanceRecord("T-002", False, today - timedelta(days=1)),
        AcceptanceRecord("T-004", False, today - timedelta(days=2)),
        AcceptanceRecord("T-001", True, today - timedelta(days=10)),
    ]

    return RiskAgentInput(
        project_id="TEAM-A-HUIDA",
        as_of=as_of,
        tasks=tasks,
        resources=resources,
        milestones=milestones,
        burn_down_series=burn_down,
        requirement_changes=requirement_changes,
        defect_snapshots=defects,
        acceptance_records=acceptance,
        dependency_completion_rate=0.58,
    )


def print_report(output) -> None:
    print("=" * 60)
    print(f"项目：{output.project_id}（A 队 · 会易达）")
    print(f"评估时间：{output.evaluated_at}（第 10 周 · 集成阶段）")
    print(f"健康度：{output.health_score:.0f}/100")
    print(f"摘要：{output.summary}")
    print("=" * 60)

    print("\n【A 队任务与分工】")
    print("  · 林业翔 — 撰写《商业计划书》")
    print("  · 马瑀阔、蒙亚舟 — AI驱动开发")
    print("  · 谢华 — AI原生运营")

    print("\n【风险登记册】")
    for risk in output.risk_register:
        print(f"\n  [{risk.level.value}] {risk.id} - {risk.title}")
        print(f"  类别：{risk.category} | 来源：{risk.source}")
        print(f"  描述：{risk.description}")
        print(f"  影响分析：{risk.impact_analysis}")
        print(f"  责任建议：{risk.owner_suggestion}")
        print(f"  应对建议：{risk.mitigation_suggestion}")

    print("\n【预警通知】")
    for alert in output.alerts:
        print(f"  - {alert.title}")
        print(f"    通知对象：{', '.join(alert.notify_targets)}")

    print("\n【系统事件】")
    for event in output.events:
        print(f"  - [{event.event_type.value}] {event.summary}")
        if event.event_type == EventType.RISK_ESCALATION:
            print(f"    -> 目标智能体：{event.payload.get('target_agent')}")
            print(f"    -> 建议动作：{event.payload.get('action')}")


def main() -> None:
    agent = RiskAgent()
    escalation_events: list[str] = []

    def on_escalation(event) -> None:
        escalation_events.append(event.summary)

    agent.event_bus.subscribe(EventType.RISK_ESCALATION, on_escalation)

    demo_input = build_demo_input()
    output = agent.evaluate(demo_input)
    print_report(output)

    print("\n【调度智能体订阅回调】")
    for msg in escalation_events:
        print(f"  收到风险升级事件：{msg}")


if __name__ == "__main__":
    main()
