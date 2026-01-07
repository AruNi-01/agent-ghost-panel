"""API 网关模块"""

import asyncio
import json
import os
import shlex
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Dict

import websockets
from websockets.server import WebSocketServerProtocol

from ..core.config import Config
from ..core.event_bus import EventBus
from ..tmux.session import SessionManager


@dataclass
class APIRoute:
    """API 路由"""

    path: str
    method: str
    handler: Callable


class APIGateway:
    """API 网关类"""

    def __init__(self, session_manager: SessionManager, event_bus: EventBus, config: Config):
        self.session_manager = session_manager
        self.event_bus = event_bus
        self.config = config
        self._server = None
        self._websocket = None
        self._connections: Dict[str, WebSocketServerProtocol] = {}

    async def start(self):
        """启动 API 服务器"""
        self._server = await websockets.serve(
            self._handle_websocket, self.config.api_host, self.config.api_port
        )

        print(f"✅ API 服务器已启动: ws://{self.config.api_host}:{self.config.api_port}")

    async def stop(self):
        """停止 API 服务器"""
        if self._server:
            self._server.close()
            await self._server.wait_closed()

        if self._websocket:
            self._websocket.close()

        print("🛑 API 服务器已停止")

    async def _handle_websocket(self, websocket: WebSocketServerProtocol, path: str):
        """处理 WebSocket 连接"""
        client_id = str(id(websocket))
        self._connections[client_id] = websocket

        print(f"🔌 客户端已连接: {client_id}")

        try:
            async for message in websocket:
                try:
                    data = json.loads(message)
                    response = await self._handle_message(data)
                    await websocket.send(json.dumps(response))
                except json.JSONDecodeError:
                    await websocket.send(json.dumps({"error": "Invalid JSON"}))
                except Exception as e:
                    await websocket.send(json.dumps({"error": str(e)}))
        except Exception as e:
            print(f"客户端断开连接: {e}")
        finally:
            del self._connections[client_id]
            print(f"🔌 客户端已断开: {client_id}")

    async def _handle_message(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """处理消息"""
        action = data.get("action")
        if not action:
            return {"error": "Missing action"}

        async_handlers = {
            "execute": self._execute_command,
            "capture": self._capture_pane,
            "split": self._split_pane,
            "switch": self._switch_pane,
            "create_session": self._create_session,
            "destroy_session": self._destroy_session,
            "diff": self._handle_diff,
            "wind": self._handle_wind,
        }

        sync_handlers = {
            "list_sessions": lambda _: self._list_sessions(),
            "get_session": self._get_session,
            "status": lambda _: self._get_status(),
        }

        handler = async_handlers.get(action)
        if handler:
            return await handler(data)

        handler = sync_handlers.get(action)
        if handler:
            return handler(data)

        return {"error": f"Unknown action: {action}"}

    async def _handle_wind(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """处理窗口导航请求"""

        direction = data.get("direction")  # "back" 或 "forward"
        session_name = data.get("session")

        if direction not in ["back", "forward"]:
            return {"error": f"Invalid direction: {direction}"}

        # 如果没有指定 session，且在 TMUX 中，则使用当前 session
        target = session_name
        if not target:
            if os.environ.get("TMUX"):
                result = subprocess.run(["tmux", "display-message", "-p", "#S"], capture_output=True, text=True)
                target = result.stdout.strip()
            else:
                # 默认使用 agp-opencode
                target = "agp-opencode"

        # 检查会话是否存在
        result = subprocess.run(["tmux", "has-session", "-t", target], capture_output=True)
        if result.returncode != 0:
            return {"error": f"Tmux session '{target}' not found"}

        cmd = "last-window" if direction == "back" else "next-window"
        try:
            subprocess.run(["tmux", cmd, "-t", target], check=True, capture_output=True)
            return {"success": True, "message": f"Switched {direction} in session '{target}'"}
        except subprocess.CalledProcessError as e:
            return {"error": f"Failed to switch window: {e.stderr.decode() if e.stderr else str(e)}"}

    async def _handle_diff(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """处理 diff 请求"""
        session_name = data.get("session", "agp-opencode")
        file_path = data.get("file")
        window_name = data.get("window", "diff")
        repo_root = os.getcwd()

        # 检查 lumen
        result = subprocess.run(["which", "lumen"], capture_output=True)
        if result.returncode != 0:
            return {"error": "lumen is not installed. Please install it with 'pip install lumen'"}

        try:
            # 1. 检查会话
            subprocess.run(["tmux", "has-session", "-t", session_name], check=True, capture_output=True)

            # 2. 计算 lumen 命令和工作目录
            lumen_cwd = repo_root
            lumen_args = ""

            if file_path:
                path_obj = Path(file_path).expanduser()
                if not path_obj.is_absolute():
                    path_obj = Path(repo_root) / path_obj
                path_obj = path_obj.resolve()

                if not path_obj.exists():
                    return {"error": f"Path not found: {file_path}"}

                if path_obj.is_dir():
                    lumen_cwd = str(path_obj)
                else:
                    lumen_args = shlex.quote(str(path_obj))
                    lumen_cwd = str(path_obj.parent)

            lumen_cmd = "lumen diff" if not lumen_args else f"lumen diff {lumen_args}"
            full_command = f"cd {shlex.quote(lumen_cwd)} && {lumen_cmd}"

            # 3. 创建新窗口（先不执行命令）
            result = subprocess.run(
                [
                    "tmux",
                    "new-window",
                    "-d",
                    "-t",
                    session_name,
                    "-n",
                    window_name,
                    "-P",
                    "-F",
                    "#{window_id}",
                ],
                check=True,
                capture_output=True,
                text=True,
            )
            new_window_id = result.stdout.strip()

            # 4. 发送命令（增加延迟确保 shell 准备好）
            time.sleep(0.3)  # 给 zsh 加载留出时间
            subprocess.run(
                f"tmux send-keys -t {new_window_id} {shlex.quote(full_command)} C-m",
                shell=True, check=True, capture_output=True
            )

            # 5. 切换到新窗口
            try:
                subprocess.run(
                    ["tmux", "select-window", "-t", new_window_id],
                    check=True, capture_output=True
                )
            except subprocess.CalledProcessError:
                # 如果切换失败，尝试使用窗口名称
                subprocess.run(
                    ["tmux", "select-window", "-t", f"{session_name}:{window_name}"],
                    check=True, capture_output=True
                )

            return {"success": True, "message": f"Diff window '{window_name}' created. Use /agp-wind-back or /agp-wind-forward to navigate."}
        except subprocess.CalledProcessError as e:
            error_msg = e.stderr.decode() if e.stderr else str(e)
            return {"error": f"Failed to execute tmux command: {error_msg}"}
        except Exception as e:
            return {"error": str(e)}

    async def _execute_command(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """执行命令"""
        session_id = data.get("session_id")
        pane_id = data.get("pane_id")
        command = data.get("command")
        timeout = data.get("timeout", 30)

        if not all([session_id, pane_id, command]):
            return {"error": "Missing required parameters"}

        session = self.session_manager.get_session(session_id)
        if not session:
            return {"error": f"Session not found: {session_id}"}

        try:
            output = await self.session_manager.execute_command(session, pane_id, command, timeout)
            return {"success": True, "output": output}
        except Exception as e:
            return {"error": str(e)}

    async def _capture_pane(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """捕获面板"""
        session_id = data.get("session_id")
        pane_id = data.get("pane_id")
        clean_ansi = data.get("clean_ansi", True)

        if not all([session_id, pane_id]):
            return {"error": "Missing required parameters"}

        session = self.session_manager.get_session(session_id)
        if not session:
            return {"error": f"Session not found: {session_id}"}

        try:
            output = await self.session_manager.capture_pane(session, pane_id, clean_ansi)
            return {"success": True, "output": output}
        except Exception as e:
            return {"error": str(e)}

    async def _split_pane(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """分割面板"""
        session_id = data.get("session_id")
        pane_type = data.get("pane_type", "custom")
        command = data.get("command")
        title = data.get("title")

        if not session_id:
            return {"error": "Missing session_id"}

        session = self.session_manager.get_session(session_id)
        if not session:
            return {"error": f"Session not found: {session_id}"}

        try:
            from ..tmux.pane import PaneType

            type_enum = PaneType(pane_type)

            pane = await self.session_manager.create_side_pane(
                session=session, pane_type=type_enum, command=command, title=title
            )

            return {"success": True, "pane_id": pane.pane_id, "pane_info": pane.info.to_dict()}
        except Exception as e:
            return {"error": str(e)}

    async def _switch_pane(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """切换面板"""
        session_id = data.get("session_id")
        pane_id = data.get("pane_id")

        if not all([session_id, pane_id]):
            return {"error": "Missing required parameters"}

        session = self.session_manager.get_session(session_id)
        if not session:
            return {"error": f"Session not found: {session_id}"}

        pane = session.get_pane(pane_id)
        if not pane:
            return {"error": f"Pane not found: {pane_id}"}

        try:
            pane.focus()
            return {"success": True}
        except Exception as e:
            return {"error": str(e)}

    async def _create_session(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """创建会话"""
        agent_type = data.get("agent_type", "custom")
        session_name = data.get("session_name")
        layout = data.get("layout", "main-vertical")

        try:
            session = await self.session_manager.create_session(
                agent_type=agent_type, session_name=session_name, layout=layout
            )

            return {"success": True, "session_info": session.get_info().to_dict()}
        except Exception as e:
            return {"error": str(e)}

    async def _destroy_session(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """销毁会话"""
        session_id = data.get("session_id")

        if not session_id:
            return {"error": "Missing session_id"}

        try:
            await self.session_manager.destroy_session(session_id)
            return {"success": True}
        except Exception as e:
            return {"error": str(e)}

    def _list_sessions(self) -> Dict[str, Any]:
        """列出所有会话"""
        sessions = self.session_manager.list_sessions()
        return {"success": True, "sessions": [s.to_dict() for s in sessions]}

    def _get_session(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """获取会话信息"""
        session_id = data.get("session_id")

        if not session_id:
            return {"error": "Missing session_id"}

        session = self.session_manager.get_session(session_id)
        if not session:
            return {"error": f"Session not found: {session_id}"}

        return {"success": True, "session_info": session.get_info().to_dict()}

    def _get_status(self) -> Dict[str, Any]:
        """获取状态"""
        return {
            "status": "running",
            "session_count": len(self.session_manager.sessions),
            "connections": len(self._connections),
        }

    def _configure_tmux_status_bar(self, session: str):
        """配置 AGP tmux 会话的状态栏"""
        import subprocess

        # 状态栏样式配置
        status_commands = [
            # 基础样式
            f"tmux set-option -t {session} status on",
            f"tmux set-option -t {session} status-interval 1",

            # 状态栏背景色
            f"tmux set-option -t {session} status-style 'bg=#1e1e2e,fg=#cdd6f4'",

            # 左侧：会话名 + 窗口信息
            f"tmux set-option -t {session} status-left-length 50",
            f"tmux set-option -t {session} status-left '#[bg=#89b4fa,fg=#1e1e2e,bold] 🤖 AGP #[bg=#45475a,fg=#89b4fa] #S #[bg=default,fg=#45475a] '",

            # 右侧：时间 + 快捷键提示
            f"tmux set-option -t {session} status-right-length 120",
            f"tmux set-option -t {session} status-right '#[fg=#45475a] #[bg=#45475a,fg=#cdd6f4] /agp-wind-back | /agp-wind-forward #[bg=#a6e3a1,fg=#1e1e2e,bold] %H:%M '",

            # 窗口列表样式
            f"tmux set-option -t {session} window-status-format '#[fg=#6c7086] #I:#W '",
            f"tmux set-option -t {session} window-status-current-format '#[bg=#fab387,fg=#1e1e2e,bold] #I:#W '",

            # 窗口居中显示
            f"tmux set-option -t {session} status-justify centre",

            # 强制清除 status-format (如果它被设置了，会覆盖 status-left/right)
            f"tmux set-option -u -t {session} status-format",
        ]

        for cmd in status_commands:
            subprocess.run(cmd, shell=True, capture_output=True)

        # 强制所有客户端更新
        subprocess.run("tmux refresh-client -S", shell=True, capture_output=True)

    async def broadcast(self, message: Dict[str, Any]):
        """广播消息到所有客户端"""
        if self._connections:
            message_str = json.dumps(message)
            await asyncio.gather(
                *[conn.send(message_str) for conn in self._connections.values()],
                return_exceptions=True,
            )
