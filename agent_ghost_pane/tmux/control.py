"""Tmux Control Mode 处理模块"""

import asyncio
import subprocess
from typing import Callable, Optional, Dict, Any
from dataclasses import dataclass
from enum import Enum


class ControlEventType(Enum):
    """Control Mode 事件类型"""

    SESSION_ADDED = "session-added"
    SESSION_CLOSED = "session-closed"
    SESSION_RENAMED = "session-renamed"
    WINDOW_ADDED = "window-added"
    WINDOW_CLOSED = "window-closed"
    WINDOW_RENAMED = "window-renamed"
    PANE_DESTROYED = "pane-destroyed"
    OUTPUT = "output"
    ERROR = "error"


@dataclass
class ControlEvent:
    """Control Mode 事件"""

    type: ControlEventType
    data: Dict[str, Any]
    raw_line: str


class ControlMode:
    """Tmux Control Mode 处理器"""

    def __init__(self, socket_path: str = "/tmp/tmux-ghost/default"):
        self.socket_path = socket_path
        self._process: Optional[subprocess.Popen] = None
        self._reader_task: Optional[asyncio.Task] = None
        self._running = False
        self._handlers: Dict[ControlEventType, Callable] = {}

    def add_handler(self, event_type: ControlEventType, handler: Callable[[ControlEvent], None]):
        """添加事件处理器"""
        self._handlers[event_type] = handler

    async def start(self):
        """启动 Control Mode"""
        if self._running:
            return

        self._running = True

        # 启动 tmux control mode
        cmd = [
            "tmux",
            "-L",
            "ghost",
            "-S",
            self.socket_path,
            "list-clients",
            "-F",
            "#{client_session}",
        ]

        # 实际使用 -C 模式
        cmd = ["tmux", "-L", "ghost", "-C"]

        self._process = await asyncio.create_subprocess_exec(
            *cmd,
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )

        # 启动读取任务
        self._reader_task = asyncio.create_task(self._read_output())

        print("✅ Tmux Control Mode 已启动")

    async def _read_output(self):
        """读取 Control Mode 输出"""
        while self._running:
            try:
                line = await self._process.stdout.readline()
                if not line:
                    break

                line = line.decode("utf-8").strip()
                await self._parse_line(line)

            except Exception as e:
                if self._running:
                    print(f"Error reading tmux control output: {e}")

    async def _parse_line(self, line: str):
        """解析 Control Mode 输出行"""
        if not line.startswith("%"):
            return

        try:
            # 解析事件类型和数据
            parts = line[1:].split(" ", 1)
            event_type_str = parts[0]
            data = parts[1] if len(parts) > 1 else ""

            event_type = ControlEventType(event_type_str)

            event = ControlEvent(
                type=event_type, data=self._parse_event_data(event_type, data), raw_line=line
            )

            # 调用处理器
            handler = self._handlers.get(event_type)
            if handler:
                handler(event)

        except ValueError:
            # 未知事件类型，忽略
            pass

    def _parse_event_data(self, event_type: ControlEventType, data: str) -> Dict[str, Any]:
        """解析事件数据"""
        result = {}

        if event_type == ControlEventType.OUTPUT:
            # output 事件: %output <pane-id> <text>
            parts = data.split(" ", 1)
            if len(parts) >= 2:
                result["pane_id"] = parts[0]
                result["text"] = parts[1]
            else:
                result["raw"] = data

        # 其他事件类型可以按需实现

        return result

    async def send_command(self, command: str):
        """发送命令到 tmux"""
        if self._process is None or self._process.returncode is not None:
            raise RuntimeError("Tmux control mode not running")

        self._process.stdin.write((command + "\n").encode())
        await self._process.stdin.drain()

    async def stop(self):
        """停止 Control Mode"""
        self._running = False

        if self._reader_task:
            self._reader_task.cancel()
            try:
                await self._reader_task
            except asyncio.CancelledError:
                pass

        if self._process:
            self._process.terminate()
            await self._process.wait()

        print("🛑 Tmux Control Mode 已停止")
