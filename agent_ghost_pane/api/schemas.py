"""API 数据模型"""

from typing import Dict, Any, Optional, List
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum


class CommandAction(Enum):
    """命令动作"""

    EXECUTE = "execute"
    CAPTURE = "capture"
    SPLIT = "split"
    SWITCH = "switch"
    KILL = "kill"


@dataclass
class CommandRequest:
    """命令请求"""

    action: CommandAction
    session_id: Optional[str] = None
    pane_id: Optional[str] = None
    command: Optional[str] = None
    options: Dict[str, Any] = field(default_factory=dict)


@dataclass
class CommandResponse:
    """命令响应"""

    success: bool
    output: Optional[str] = None
    error: Optional[str] = None
    pane_info: Optional[Dict[str, Any]] = None


@dataclass
class PaneInfo:
    """面板信息"""

    pane_id: str
    window_id: str
    session_id: str
    title: str
    pane_type: str
    current_command: Optional[str] = None
    created_at: datetime = field(default_factory=datetime.now)


@dataclass
class SessionInfo:
    """会话信息"""

    session_id: str
    session_name: str
    agent_type: str
    panes: List[PaneInfo] = field(default_factory=list)
    created_at: datetime = field(default_factory=datetime.now)


@dataclass
class EventMessage:
    """事件消息"""

    type: str
    payload: Dict[str, Any] = field(default_factory=dict)
    timestamp: datetime = field(default_factory=datetime.now)


@dataclass
class SplitOptions:
    """分割选项"""

    direction: str = "horizontal"  # horizontal, vertical
    size: Optional[int] = None
    attach: bool = False


@dataclass
class ExecuteOptions:
    """执行选项"""

    timeout: int = 30
    clean_ansi: bool = True
    background: bool = False


@dataclass
class MonitorOptions:
    """监控选项"""

    follow: bool = True
    lines: int = 100
    tail: bool = False
