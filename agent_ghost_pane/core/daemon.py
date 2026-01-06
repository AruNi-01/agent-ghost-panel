"""守护进程主模块"""

import asyncio
import signal
import sys
from pathlib import Path
from typing import Optional
import libtmux

from .config import Config
from .event_bus import EventBus, Event, EventType
from ..tmux.session import SessionManager
from ..api.gateway import APIGateway
from ..tools.mcp import MCPBridge


class GhostDaemon:
    """Ghost 守护进程主类"""

    def __init__(self, config: Optional[Config] = None):
        self.config = config or Config()
        self.event_bus = EventBus()
        self.session_manager: Optional[SessionManager] = None
        self.api_gateway: Optional[APIGateway] = None
        self.mcp_bridge: Optional[MCPBridge] = None
        self._running = False
        self._server: Optional[libtmux.Server] = None

    def initialize(self):
        """初始化守护进程"""
        # 确保目录存在
        self.config.ensure_directories()

        # 初始化 tmux server
        self._server = libtmux.Server(socket_path=self.config.tmux_socket_path)

        # 初始化各模块
        self.session_manager = SessionManager(
            server=self._server, event_bus=self.event_bus, config=self.config
        )

        self.api_gateway = APIGateway(
            session_manager=self.session_manager, event_bus=self.event_bus, config=self.config
        )

        self.mcp_bridge = MCPBridge(session_manager=self.session_manager, event_bus=self.event_bus)

        # 注册信号处理
        signal.signal(signal.SIGINT, self._handle_shutdown)
        signal.signal(signal.SIGTERM, self._handle_shutdown)

    def _handle_shutdown(self, signum, frame):
        """处理关闭信号"""
        print("\n🛑 收到关闭信号，正在停止 Ghost...")
        self.stop()
        sys.exit(0)

    async def start(self):
        """启动守护进程"""
        self._running = True

        # 初始化
        self.initialize()

        # 启动事件总线
        self.event_bus.start()

        # 发送系统就绪事件
        self.event_bus.emit(
            Event(
                type=EventType.SYSTEM_READY,
                source="daemon",
                payload={"config": self.config.__dict__},
            )
        )

        # 启动 API 网关
        await self.api_gateway.start()

        # 启动 MCP 桥接
        await self.mcp_bridge.start()

        print("🚀 Ghost 守护进程已启动")
        print(f"📡 API 端点: {self.config.api_host}:{self.config.api_port}")
        print(f"🔌 Unix Socket: {self.config.api_socket_path}")

        # 保持运行
        while self._running:
            await asyncio.sleep(1)

    def stop(self):
        """停止守护进程"""
        self._running = False

        # 停止各模块
        if self.api_gateway:
            asyncio.create_task(self.api_gateway.stop())

        if self.mcp_bridge:
            asyncio.create_task(self.mcp_bridge.stop())

        # 发送关闭事件
        self.event_bus.emit(Event(type=EventType.SYSTEM_SHUTDOWN, source="daemon"))

        # 停止事件总线
        self.event_bus.stop()

        print("👋 Ghost 守护进程已停止")


async def main():
    """主入口"""
    daemon = GhostDaemon()
    await daemon.start()


if __name__ == "__main__":
    asyncio.run(main())
