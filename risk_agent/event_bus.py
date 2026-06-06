"""事件总线：向编排层与调度智能体发布事件。"""

from __future__ import annotations

from collections import defaultdict
from typing import Callable

from .models import AgentEvent, EventType


EventHandler = Callable[[AgentEvent], None]


class EventBus:
    """轻量级内存事件总线，支持订阅与发布。"""

    def __init__(self) -> None:
        self._subscribers: dict[EventType, list[EventHandler]] = defaultdict(list)
        self._history: list[AgentEvent] = []

    def subscribe(self, event_type: EventType, handler: EventHandler) -> None:
        self._subscribers[event_type].append(handler)

    def publish(self, event: AgentEvent) -> None:
        self._history.append(event)
        for handler in self._subscribers.get(event.event_type, []):
            handler(event)

    @property
    def history(self) -> list[AgentEvent]:
        return list(self._history)
