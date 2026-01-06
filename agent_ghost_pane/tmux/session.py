"""会话管理模块"""

from typing import Optional, Dict, List, Any
from dataclasses import dataclass, field
from datetime import datetime
import libtmux

from .pane import Pane, PaneType, PaneInfo
from ..core.event_bus import EventBus, Event, EventType
from ..core.config import Config
from ..utils.ansi import ANSICleaner


@dataclass
class SessionInfo:
    """会话信息数据类"""

    session_id: str  # tmux session ID (如 $1)
    session_name: str  # 会话名称
    agent_type: str  # Agent 类型 (opencode, claude-code, etc.)
    panes: List[PaneInfo] = field(default_factory=list)
    created_at: datetime = field(default_factory=datetime.now)
    last_activity: datetime = field(default_factory=datetime.now)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "session_id": self.session_id,
            "session_name": self.session_name,
            "agent_type": self.agent_type,
            "panes": [p.to_dict() for p in self.panes],
            "created_at": self.created_at.isoformat(),
            "last_activity": self.last_activity.isoformat(),
        }


@dataclass
class AgentSession:
    """Agent 会话类"""

    session: libtmux.Session
    agent_type: str
    main_pane: Pane
    side_panes: Dict[str, Pane] = field(default_factory=dict)
    created_at: datetime = field(default_factory=datetime.now)

    @property
    def session_id(self) -> str:
        return self.session.id

    @property
    def session_name(self) -> str:
        return self.session.name

    def get_pane(self, pane_id: str) -> Optional[Pane]:
        """获取指定面板"""
        if self.main_pane.pane_id == pane_id:
            return self.main_pane
        return self.side_panes.get(pane_id)

    def get_info(self) -> SessionInfo:
        """获取会话信息"""
        panes = [self.main_pane.info]
        panes.extend([p.info for p in self.side_panes.values()])

        return SessionInfo(
            session_id=self.session_id,
            session_name=self.session_name,
            agent_type=self.agent_type,
            panes=panes,
        )


class SessionManager:
    """会话管理器"""

    def __init__(self, server: libtmux.Server, event_bus: EventBus, config: Config):
        self.server = server
        self.event_bus = event_bus
        self.config = config
        self.sessions: Dict[str, AgentSession] = {}
        self.ansi_cleaner = ANSICleaner()

        # 设置默认 ANSI 清洗器
        self._configure_pane_cleaner()

    def _configure_pane_cleaner(self):
        """配置面板 ANSI 清洗器"""
        # 全局配置，确保所有新面板使用 ANSI 清洗
        pass

    async def create_session(
        self, agent_type: str, session_name: Optional[str] = None, layout: str = "main-vertical"
    ) -> AgentSession:
        """创建新的 Agent 会话"""

        # 生成会话名称
        if session_name is None:
            import uuid

            session_name = f"{self.config.session_prefix}{agent_type}-{uuid.uuid4().hex[:8]}"

        # 创建 tmux 会话
        session = self.server.new_session(
            session_name=session_name,
            start_directory=None,  # 使用当前目录
            attach=False,
        )

        # 创建主面板
        window = session.attached_window
        main_pane = Pane(
            pane=window.attached_pane, pane_type=PaneType.MAIN, title=f"{agent_type}-main"
        )

        # 创建 Agent 会话对象
        agent_session = AgentSession(session=session, agent_type=agent_type, main_pane=main_pane)

        # 注册会话
        self.sessions[session.id] = agent_session

        # 发送事件
        self.event_bus.emit(
            Event(
                type=EventType.SESSION_CREATED,
                source="session_manager",
                payload={"session": agent_session.get_info().to_dict()},
            )
        )

        return agent_session

    async def create_side_pane(
        self,
        session: AgentSession,
        pane_type: PaneType,
        command: Optional[str] = None,
        title: Optional[str] = None,
    ) -> Pane:
        """创建侧边面板"""

        window = session.session.attached_window

        # 分割窗口
        new_pane = window.split_window(attach=False, start_directory=None)

        # 创建 Pane 对象
        pane = Pane(pane=new_pane, pane_type=pane_type, title=title or f"{pane_type.value}")

        # 如果指定了命令，则执行
        if command:
            pane.send_command(command)

        # 注册面板
        session.side_panes[pane.pane_id] = pane

        # 发送事件
        self.event_bus.emit(
            Event(
                type=EventType.PANE_CREATED,
                source="session_manager",
                payload={"session_id": session.session_id, "pane": pane.info.to_dict()},
            )
        )

        return pane

    async def create_diff_pane(
        self, session: AgentSession, command: str = "git diff --color"
    ) -> Pane:
        """创建 Diff 专用面板"""
        return await self.create_side_pane(
            session=session, pane_type=PaneType.DIFF, command=command, title="diff"
        )

    async def create_logs_pane(
        self, session: AgentSession, command: str = "tail -f /dev/null"
    ) -> Pane:
        """创建日志监控面板"""
        return await self.create_side_pane(
            session=session, pane_type=PaneType.LOGS, command=command, title="logs"
        )

    async def create_monitor_pane(self, session: AgentSession, command: str = "htop") -> Pane:
        """创建系统监控面板"""
        return await self.create_side_pane(
            session=session, pane_type=PaneType.MONITOR, command=command, title="monitor"
        )

    async def create_interactive_pane(self, session: AgentSession, command: str = None) -> Pane:
        """创建交互式面板"""
        return await self.create_side_pane(
            session=session, pane_type=PaneType.INTERACTIVE, command=command, title="interactive"
        )

    async def execute_command(
        self, session: AgentSession, pane_id: str, command: str, timeout: int = 30
    ) -> str:
        """在指定面板执行命令"""

        pane = session.get_pane(pane_id)
        if pane is None:
            raise ValueError(f"Pane {pane_id} not found")

        # 发送命令
        pane.send_command(command)

        # 等待命令执行（简化版，实际应检测提示符）
        import asyncio

        await asyncio.sleep(0.5)

        # 捕获输出
        output = pane.capture_output(clean_ansi=True)

        return output

    async def capture_pane(
        self, session: AgentSession, pane_id: str, clean_ansi: bool = True
    ) -> str:
        """捕获面板内容"""

        pane = session.get_pane(pane_id)
        if pane is None:
            raise ValueError(f"Pane {pane_id} not found")

        return pane.capture_output(clean_ansi=clean_ansi)

    async def destroy_session(self, session_id: str):
        """销毁会话"""

        if session_id not in self.sessions:
            raise ValueError(f"Session {session_id} not found")

        session = self.sessions[session_id]

        # 销毁所有面板
        for pane in session.side_panes.values():
            try:
                pane.kill()
            except Exception:
                pass

        try:
            session.main_pane.kill()
        except Exception:
            pass

        # 销毁 tmux 会话
        try:
            session.session.kill_session()
        except Exception:
            pass

        # 移除会话
        del self.sessions[session_id]

        # 发送事件
        self.event_bus.emit(
            Event(
                type=EventType.SESSION_DESTROYED,
                source="session_manager",
                payload={"session_id": session_id},
            )
        )

    def list_sessions(self) -> List[SessionInfo]:
        """列出所有会话"""
        return [s.get_info() for s in self.sessions.values()]

    def get_session(self, session_id: str) -> Optional[AgentSession]:
        """获取会话"""
        return self.sessions.get(session_id)
