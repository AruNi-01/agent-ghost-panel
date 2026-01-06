"""
Agent Ghost Panel - 基于 Tmux 的通用 AI Agent 终端多路复用与交互增强框架

让 AI Agent 在终端中拥有"幽灵"般的能力：
- 静默运行，不阻塞用户交互
- 动态创建和管理侧边面板
- 处理交互式命令（ssh, sudo 等）
- 并行执行和监控任务
"""

__version__ = "0.1.0"
__author__ = "Your Name"

from .core.daemon import GhostDaemon
from .core.config import Config
from .tmux.session import SessionManager
from .tmux.pane import Pane, PaneType
from .api.gateway import APIGateway

__all__ = [
    "GhostDaemon",
    "Config",
    "SessionManager",
    "Pane",
    "PaneType",
    "APIGateway",
]
