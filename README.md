# 风险管理智能体（Risk Agent）

面向 A 队（会易达）项目管理场景的风险智能体实现，采用 **规则检测 + 趋势分析 + LLM 解释** 三段式架构，对应《AI 智能体架构设计》文档 3.3 节。

演示数据基于课程计划中的 A 队分工：

| 任务 | 负责人 |
|------|--------|
| 撰写《商业计划书》 | 林业翔 |
| AI驱动开发 | 马瑀阔、蒙亚舟 |
| AI原生运营 | 谢华 |

## 环境要求

- [Miniconda](https://docs.conda.io/en/latest/miniconda.html) 或 [Anaconda](https://www.anaconda.com/)
- Python 3.11（推荐）

## 安装

### 方式一：使用 environment.yml（推荐）

在项目根目录执行：

```bash
conda env create -f environment.yml
conda activate risk-agent
```

### 方式二：手动创建环境

```bash
conda create -n risk-agent python=3.11 -y
conda activate risk-agent
pip install -r requirements.txt
```

### 可选：启用 LLM 解释层

默认使用模板解释器，无需 API。若需调用大语言模型生成风险说明：

```bash
conda activate risk-agent
pip install "openai>=1.0.0"
export OPENAI_API_KEY="your-api-key"
# 如使用兼容接口，可额外设置：
# export OPENAI_BASE_URL="https://your-api-endpoint/v1"
```

## 运行

激活环境后，在项目根目录运行演示：

```bash
conda activate risk-agent
python -m risk_agent.demo
```

若本机存在 `python` 别名（例如指向系统 Python），请改用 Conda 环境中的解释器：

```bash
conda activate risk-agent
$CONDA_PREFIX/bin/python -m risk_agent.demo
```

或不激活环境直接运行：

```bash
conda run -n risk-agent python -m risk_agent.demo
```

预期输出包括：

- A 队任务分工与当前阶段说明（第 10 周集成阶段）
- 项目健康度评分
- 风险登记册（等级、影响分析、责任与应对建议）
- 预警通知
- 向调度智能体发送的「风险升级」事件

## 在代码中使用

```python
from datetime import datetime
from risk_agent import RiskAgent, RiskAgentInput, EventType

agent = RiskAgent()

# 订阅风险升级事件（对接调度智能体）
agent.event_bus.subscribe(
    EventType.RISK_ESCALATION,
    lambda event: print(event.summary),
)

data = RiskAgentInput(
    project_id="TEAM-A-HUIDA",
    as_of=datetime.now(),
    tasks=[...],
    resources=[...],
    milestones=[...],
    burn_down_series=[...],
    requirement_changes=[...],
    defect_snapshots=[...],
    acceptance_records=[...],
    dependency_completion_rate=0.85,
)

output = agent.evaluate(data)
print(output.summary)
print(output.risk_register)
```

## 项目结构

```
risk_agent/
├── agent.py           # 风险智能体主入口
├── rule_engine.py     # 规则检测层
├── trend_analyzer.py  # 趋势分析层
├── llm_explainer.py   # LLM / 模板解释层
├── event_bus.py       # 事件总线
├── models.py          # 数据模型
├── config.py          # 阈值配置
└── demo.py            # 演示脚本（A 队会易达示例）
environment.yml        # Conda 环境定义
requirements.txt       # pip 依赖（可选）
```

## 常用命令

| 命令 | 说明 |
|------|------|
| `conda activate risk-agent` | 激活环境 |
| `conda deactivate` | 退出环境 |
| `conda env remove -n risk-agent` | 删除环境 |
| `python -m risk_agent.demo` | 运行演示 |

## 说明

- 核心检测与趋势分析不依赖第三方库，适合课程演示与离线运行。
- 阈值可在 `risk_agent/config.py` 的 `RiskThresholds` 中调整。
- 当风险等级为「高」或「严重」时，系统自动发布 `风险升级` 事件，供调度智能体触发重排期。
