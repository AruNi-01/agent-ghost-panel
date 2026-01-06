"""事件总线模块"""

from enum import Enum
from typing import Callable, Dict, List, Any, Optional
from dataclasses import dataclass, field
from datetime import datetime
import asyncio


class EventType(Enum):
    """事件类型枚举"""

    # 会话事件
    SESSION_CREATED = "session_created"
    SESSION_DESTROYED = "session_destroyed"
    SESSION_ATTACHED = "session_attached"

    # 面板事件
    PANE_CREATED = "pane_created"
    PANE_DESTROYED = "pane_destroyed"
    PANE_OUTPUT = "pane_output"
    PANE_RESIZED = "pane_resized"

    # 命令事件
    COMMAND_STARTED = "command_started"
    COMMAND_COMPLETED = "command_completed"
    COMMAND_FAILED = "command_failed"

    # Agent 事件
    AGENT_CONNECTED = "agent_connected"
    AGENT_DISCONNECTED = "agent_disconnected"
    AGENT_MESSAGE = "agent_message"

    # 系统事件
    SYSTEM_READY = "system_ready"
    SYSTEM_SHUTDOWN = "system_shutdown"
    ERROR = "error"


@dataclass
class Event:
    """事件数据类"""

    type: EventType
    payload: Dict[str, Any] = field(default_factory=dict)
    timestamp: datetime = field(default_factory=datetime.now)
    source: str = "system"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "type": self.type.value,
            "payload": self.payload,
            "timestamp": self.timestamp.isoformat(),
            "source": self.source,
        }


class EventBus:
    """事件总线类"""

    def __init__(self):
        self._subscribers: Dict[EventType, List[Callable]] = {}
        self._all_subscribers: List[Callable] = []
        self._running = False
        self._queue: asyncio.Queue = asyncio.Queue()
        self._processor_task: Optional[asyncio.Task] = None

    def subscribe(self, event_type: EventType, callback: Callable[[Event], None]):
        """订阅特定事件类型"""
        if event_type not in self._subscribers:
            self._subscribers[event_type] = []
        self._subscribers[event_type].append(callback)

    def subscribe_all(self, callback: Callable[[Event], None]):
        """订阅所有事件"""
        self._all_subscribers.append(callback)

    def unsubscribe(self, event_type: EventType, callback: Callable[[Event], None]):
        """取消订阅"""
        if event_type in self._subscribers:
            self._subscribers[event_type].remove(callback)

    def emit(self, event: Event):
        """发送事件（同步）"""
        # 调用特定类型订阅者
        if event.type in self._subscribers:
            for callback in self._subscribers[event.type]:
                try:
                    callback(event)
                except Exception as e:
                    print(f"Error in event callback: {e}")

        # 调用全局订阅者
        for callback in self._all_subscribers:
            try:
                callback(event)
            except Exception as e:
                print(f"Error in global event callback: {e}")

    async def emit_async(self, event: Event):
        """异步发送事件"""
        await self._queue.put(event)

    async def _process_events(self):
        """事件处理协程"""
        while self._running:
            try:
                event = await asyncio.wait_for(self._queue.get(), timeout=1.0)
                self.emit(event)
            except asyncio.TimeoutError:
                continue
            except Exception as e:
                print(f"Error processing event: {e}")

    def start(self):
        """启动事件总线"""
        self._running = True
        self._processor_task = asyncio.create_task(self._process_events())

    def stop(self):
        """停止事件总线"""
        self._running = False
        if self._processor_task:
            self._processor_task.cancel()
            try:
                self._processor_task.result()
            except asyncio.CancelledError:
                pass
