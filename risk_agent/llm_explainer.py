"""LLM 解释层：将检测信号转化为项目管理语言。"""

from __future__ import annotations

import json
import os
from abc import ABC, abstractmethod
from typing import Protocol

from .models import DetectionSignal, RiskItem, RiskLevel


class LLMClient(Protocol):
    def complete(self, system_prompt: str, user_prompt: str) -> str: ...


class BaseExplainer(ABC):
    @abstractmethod
    def explain(self, signals: list[DetectionSignal], project_id: str) -> list[RiskItem]:
        ...


class TemplateExplainer(BaseExplainer):
    """无 LLM 依赖的模板解释器，适合演示与单元测试。"""

    CATEGORY_OWNER_MAP = {
        "进度滞后": "任务负责人 / 项目经理",
        "资源过载": "资源经理 / 项目经理",
        "关键任务阻塞": "阻塞任务负责人",
        "验收失败": "质量负责人 / 开发负责人",
        "依赖完成率": "计划专员 / 项目经理",
        "里程碑风险": "项目经理",
        "燃尽趋势": "Scrum Master / 项目经理",
        "需求变更": "产品负责人 / 需求智能体",
        "缺陷爆发": "测试负责人 / 开发负责人",
    }

    CATEGORY_MITIGATION_MAP = {
        "进度滞后": "评估关键路径剩余工作，考虑加班、并行化或范围裁剪；触发调度智能体重排。",
        "资源过载": "重新分配任务负载，临时增援或降低并行度。",
        "关键任务阻塞": "召开阻塞解除会议，明确依赖方与解决时限。",
        "验收失败": "复盘验收失败根因，补充测试与代码评审。",
        "依赖完成率": "优先完成上游依赖，调整下游任务启动条件。",
        "里程碑风险": "更新里程碑预测，制定恢复计划或调整里程碑日期。",
        "燃尽趋势": "对比基线与实际速率，识别瓶颈任务并加速处理。",
        "需求变更": "冻结非必要变更，评估变更对排期与风险的影响。",
        "缺陷爆发": "启动缺陷收敛专项，优先修复阻塞性缺陷。",
    }

    def explain(self, signals: list[DetectionSignal], project_id: str) -> list[RiskItem]:
        risks: list[RiskItem] = []
        for idx, signal in enumerate(signals, start=1):
            level = self._score_to_level(signal.severity_score)
            risks.append(
                RiskItem(
                    id=f"{project_id}-RISK-{idx:03d}",
                    title=signal.title,
                    description=signal.description,
                    level=level,
                    probability=min(1.0, signal.severity_score + 0.1),
                    impact=min(1.0, signal.severity_score + 0.15),
                    source="规则检测" if signal.code.startswith("RULE_") else "趋势分析",
                    category=signal.category,
                    owner_suggestion=self.CATEGORY_OWNER_MAP.get(signal.category, "项目经理"),
                    mitigation_suggestion=self.CATEGORY_MITIGATION_MAP.get(
                        signal.category, "进一步分析并制定应对计划。"
                    ),
                    impact_analysis=self._build_impact_analysis(signal),
                    related_task_ids=signal.related_task_ids,
                    signals=[signal],
                )
            )
        return risks

    @staticmethod
    def _score_to_level(score: float) -> RiskLevel:
        if score >= 0.80:
            return RiskLevel.CRITICAL
        if score >= 0.65:
            return RiskLevel.HIGH
        if score >= 0.45:
            return RiskLevel.MEDIUM
        return RiskLevel.LOW

    @staticmethod
    def _build_impact_analysis(signal: DetectionSignal) -> str:
        scope_parts = []
        if signal.related_task_ids:
            scope_parts.append(f"关联任务：{', '.join(signal.related_task_ids)}")
        if signal.related_owners:
            scope_parts.append(f"关联角色：{', '.join(signal.related_owners)}")
        scope = "；".join(scope_parts) if scope_parts else "影响范围待进一步确认"
        return (
            f"风险来源：{signal.category}；{scope}。"
            f"严重程度评分 {signal.severity_score:.2f}。"
        )


class LLMExplainer(BaseExplainer):
    """调用大语言模型生成可解释的风险说明。"""

    SYSTEM_PROMPT = """你是 A 队项目管理系统的风险智能体。
请将检测到的风险信号转化为项目管理语言，输出 JSON 数组，每个元素包含：
title, description, level(低/中/高/严重), probability(0-1), impact(0-1),
owner_suggestion, mitigation_suggestion, impact_analysis。
保持专业、简洁、可执行。"""

    def __init__(self, client: LLMClient, fallback: BaseExplainer | None = None) -> None:
        self.client = client
        self.fallback = fallback or TemplateExplainer()

    def explain(self, signals: list[DetectionSignal], project_id: str) -> list[RiskItem]:
        if not signals:
            return []

        payload = [
            {
                "code": s.code,
                "category": s.category,
                "title": s.title,
                "description": s.description,
                "severity_score": s.severity_score,
                "evidence": s.evidence,
                "related_task_ids": s.related_task_ids,
                "related_owners": s.related_owners,
            }
            for s in signals
        ]
        user_prompt = (
            f"项目编号：{project_id}\n"
            f"请为以下 {len(signals)} 条风险信号生成风险登记册条目：\n"
            f"{json.dumps(payload, ensure_ascii=False, indent=2)}"
        )

        try:
            raw = self.client.complete(self.SYSTEM_PROMPT, user_prompt)
            return self._parse_llm_response(raw, signals, project_id)
        except Exception:
            return self.fallback.explain(signals, project_id)

    def _parse_llm_response(
        self, raw: str, signals: list[DetectionSignal], project_id: str
    ) -> list[RiskItem]:
        text = raw.strip()
        if "```" in text:
            text = text.split("```")[1]
            if text.startswith("json"):
                text = text[4:]
        data = json.loads(text)
        if isinstance(data, dict):
            data = [data]

        level_map = {
            "低": RiskLevel.LOW,
            "中": RiskLevel.MEDIUM,
            "高": RiskLevel.HIGH,
            "严重": RiskLevel.CRITICAL,
        }

        risks: list[RiskItem] = []
        for idx, (item, signal) in enumerate(zip(data, signals), start=1):
            risks.append(
                RiskItem(
                    id=f"{project_id}-RISK-{idx:03d}",
                    title=item.get("title", signal.title),
                    description=item.get("description", signal.description),
                    level=level_map.get(item.get("level", "中"), RiskLevel.MEDIUM),
                    probability=float(item.get("probability", signal.severity_score)),
                    impact=float(item.get("impact", signal.severity_score)),
                    source="规则检测" if signal.code.startswith("RULE_") else "趋势分析",
                    category=signal.category,
                    owner_suggestion=item.get("owner_suggestion", "项目经理"),
                    mitigation_suggestion=item.get(
                        "mitigation_suggestion", "制定专项应对计划。"
                    ),
                    impact_analysis=item.get("impact_analysis", signal.description),
                    related_task_ids=signal.related_task_ids,
                    signals=[signal],
                )
            )
        return risks


class OpenAICompatibleClient:
    """OpenAI 兼容 API 客户端（可选）。"""

    def __init__(
        self,
        api_key: str | None = None,
        base_url: str | None = None,
        model: str = "gpt-4o-mini",
    ) -> None:
        self.api_key = api_key or os.getenv("OPENAI_API_KEY", "")
        self.base_url = base_url or os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1")
        self.model = model

    def complete(self, system_prompt: str, user_prompt: str) -> str:
        try:
            from openai import OpenAI
        except ImportError as exc:
            raise RuntimeError("请安装 openai 包：pip install openai") from exc

        client = OpenAI(api_key=self.api_key, base_url=self.base_url)
        response = client.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            temperature=0.2,
        )
        return response.choices[0].message.content or ""
