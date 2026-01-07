"""API 网关模块"""

import asyncio
import json
from typing import Dict, Any, Optional, Callable
from dataclasses import dataclass, field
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

        if action == "execute":
            return await self._execute_command(data)
        elif action == "capture":
            return await self._capture_pane(data)
        elif action == "split":
            return await self._split_pane(data)
        elif action == "switch":
            return await self._switch_pane(data)
        elif action == "create_session":
            return await self._create_session(data)
        elif action == "destroy_session":
            return await self._destroy_session(data)
        elif action == "list_sessions":
            return self._list_sessions()
        elif action == "get_session":
            return self._get_session(data)
        elif action == "status":
            return self._get_status()
        elif action == "diff":
            return await self._handle_diff(data)
        elif action == "wind":
            return await self._handle_wind(data)
        else:
            return {"error": f"Unknown action: {action}"}

    async def _handle_wind(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """处理窗口导航请求"""
        import subprocess
        import os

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
        import os
        import subprocess

        session_name = data.get("session", "agp-opencode")
        file_path = data.get("file")
        window_name = data.get("window", "diff")

        # 检查 lumen
        result = subprocess.run(["which", "lumen"], capture_output=True)
        if result.returncode != 0:
            return {"error": "lumen is not installed. Please install it with 'pip install lumen'"}

        try:
            # 1. 检查会话
            subprocess.run(["tmux", "has-session", "-t", session_name], check=True, capture_output=True)

            # 2. 获取当前窗口 ID，用于返回
            result = subprocess.run(
                ["tmux", "display-message", "-p", "#{window_id}"],
                capture_output=True, text=True
            )
            prev_window_id = result.stdout.strip()

            # 3. 创建新窗口
            result = subprocess.run(
                ["tmux", "new-window", "-d", "-t", session_name, "-n", window_name, "-P", "-F", "#{window_id}"],
                check=True, capture_output=True, text=True
            )
            new_window_id = result.stdout.strip()

            # 4. 构建命令：执行完 lumen 后自动切回原窗口并销毁 diff 窗口
            if file_path:
                lumen_cmd = f"cd {file_path} && lumen diff"
            else:
                lumen_cmd = "lumen diff"

            # 组合命令
            # full_cmd = f"{lumen_cmd}; tmux select-window -t {prev_window_id} && tmux kill-window -t {new_window_id}"
            full_cmd = lumen_cmd

            # 5. 发送命令
            subprocess.run(
                f"tmux send-keys -t {new_window_id} 'cd {os.getcwd()}' C-m",
                shell=True, check=True, capture_output=True
            )
            subprocess.run(
                f"tmux send-keys -t {new_window_id} '{full_cmd}' C-m",
                shell=True, check=True, capture_output=True
            )

            # 6. 切换到新窗口
            subprocess.run(["tmux", "select-window", "-t", new_window_id], check=True)

            return {"success": True, "message": f"Diff window '{window_name}' created."}
        except subprocess.CalledProcessError as e:
            return {"error": f"Failed to execute tmux command: {e.stderr.decode() if e.stderr else str(e)}"}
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

    async def broadcast(self, message: Dict[str, Any]):
        """广播消息到所有客户端"""
        if self._connections:
            message_str = json.dumps(message)
            await asyncio.gather(
                *[conn.send(message_str) for conn in self._connections.values()],
                return_exceptions=True,
            )
