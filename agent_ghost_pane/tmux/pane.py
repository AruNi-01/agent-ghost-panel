"""面板管理模块"""

from enum import Enum
from typing import Optional, Dict, Any, List
from dataclasses import dataclass, field
from datetime import datetime
import libtmux


class PaneType(Enum):
    """面板类型枚举"""

    MAIN = "main"  # 主面板（Agent 运行）
    DIFF = "diff"  # Diff 面板
    LOGS = "logs"  # 日志面板
    MONITOR = "monitor"  # 监控面板
    INTERACTIVE = "interactive"  # 交互式面板
    CUSTOM = "custom"  # 自定义面板


@dataclass
class PaneInfo:
    """面板信息数据类"""

    pane_id: str  # tmux pane ID (如 %1)
    window_id: str  # 所属 window ID
    session_id: str  # 所属 session ID
    pane_type: PaneType
    title: str
    current_command: Optional[str] = None
    created_at: datetime = field(default_factory=datetime.now)
    last_activity: datetime = field(default_factory=datetime.now)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "pane_id": self.pane_id,
            "window_id": self.window_id,
            "session_id": self.session_id,
            "pane_type": self.pane_type.value,
            "title": self.title,
            "current_command": self.current_command,
            "created_at": self.created_at.isoformat(),
            "last_activity": self.last_activity.isoformat(),
        }


class Pane:
    """面板控制类"""

    def __init__(
        self, pane: libtmux.Pane, pane_type: PaneType = PaneType.MAIN, title: str = "untitled"
    ):
        self._pane = pane
        self.pane_type = pane_type
        self.title = title
        self._ansi_cleaner = None

    @property
    def pane_id(self) -> str:
        return self._pane.id

    @property
    def window_id(self) -> str:
        return self._pane.window.id

    @property
    def session_id(self) -> str:
        return self._pane.session.id

    @property
    def info(self) -> PaneInfo:
        return PaneInfo(
            pane_id=self.pane_id,
            window_id=self.window_id,
            session_id=self.session_id,
            pane_type=self.pane_type,
            title=self.title,
        )

    def send_keys(self, keys: str, enter: bool = True):
        """发送按键到面板"""
        self._pane.send_keys(keys, enter=enter)

    def send_command(self, command: str):
        """发送命令并执行"""
        self.send_keys(command, enter=True)

    def capture_output(self, clean_ansi: bool = True) -> str:
        """捕获面板输出"""
        output = self._pane.capture_pane().stdout
        if clean_ansi and self._ansi_cleaner:
            output = self._ansi_cleaner.clean(output)
        return output

    def clear(self):
        """清空面板"""
        self.send_keys("clear", enter=True)

    def resize(self, width: int = None, height: int = None):
        """调整面板大小"""
        # TODO: 实现面板大小调整
        pass

    def focus(self):
        """聚焦此面板"""
        self._pane.select()

    def kill(self):
        """关闭面板"""
        self._pane.kill()

    def set_title(self, title: str):
        """设置面板标题"""
        self.title = title
        self._pane.window.rename_window(title)

    def rename(self, name: str):
        """重命名面板"""
        self.set_title(name)
