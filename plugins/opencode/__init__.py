"""
AGP Plugin for OpenCode - Agent Ghost Panel 集成
OpenCode 插件：终端多路复用与交互增强

功能：
- /diff - 在 tmux 新窗口显示 git diff（使用 lumen）
- /status - 查看 AGP 状态
- /logs - 监控日志文件
- /interactive - 打开交互式终端
"""

import json
import os
import socket
import subprocess
from typing import Any, Dict

# 插件元数据
PLUGIN_NAME = "agent-ghost-panel"
PLUGIN_VERSION = "0.2.0"
PLUGIN_DESCRIPTION = "基于 Tmux 的终端多路复用与交互增强"

# AGP 配置
AGP_HOST = "127.0.0.1"
AGP_PORT = 8765
AGP_TMUX_SESSION = "agp-opencode"


class AGPPlugin:
    """AGP OpenCode 插件"""

    name = PLUGIN_NAME
    version = PLUGIN_VERSION
    description = PLUGIN_DESCRIPTION

    # 插件加载时调用
    @staticmethod
    def on_load():
        print("🔌 AGP Plugin loaded: Agent Ghost Panel")

        # 确保 AGP 守护进程运行
        _ensure_daemon()

    # 插件卸载时调用
    @staticmethod
    def on_unload():
        print("👋 AGP Plugin unloaded")

    # 获取命令列表
    @staticmethod
    def get_commands() -> list:
        return [
            {
                "name": "diff",
                "description": "在 tmux 新窗口显示 git diff（带颜色高亮）",
                "usage": "/diff [file]",
                "aliases": ["d"],
            },
            {
                "name": "status",
                "description": "查看 AGP 状态",
                "usage": "/status",
                "aliases": ["s"],
            },
            {
                "name": "logs",
                "description": "监控日志文件",
                "usage": "/logs <log_file>",
                "aliases": ["l"],
            },
            {
                "name": "interactive",
                "description": "打开交互式终端（ssh/sudo 等）",
                "usage": "/interactive [command]",
                "aliases": ["i"],
            },
            {
                "name": "sessions",
                "description": "列出所有 tmux 会话",
                "usage": "/sessions",
                "aliases": ["ss"],
            },
        ]

    # 执行命令
    @staticmethod
    async def execute(command: str, args: list) -> Dict[str, Any]:
        """执行 AGP 命令"""
        cmd = command.lower()

        if cmd in ["diff", "d"]:
            return await _cmd_diff(args)
        elif cmd in ["status", "s"]:
            return await _cmd_status()
        elif cmd in ["logs", "l"]:
            return await _cmd_logs(args)
        elif cmd in ["interactive", "i"]:
            return await _cmd_interactive(args)
        elif cmd in ["sessions", "ss"]:
            return await _cmd_sessions()

        return {"success": False, "error": f"Unknown command: {command}"}


# ============================================================================
# 命令实现
# ============================================================================


async def _cmd_diff(args: list) -> Dict[str, Any]:
    """执行 /diff 命令 - 在 tmux 新窗口显示 diff"""
    file_arg = args[0] if args else None

    # 检查 tmux
    result = subprocess.run(["which", "tmux"], capture_output=True)
    if result.returncode != 0:
        return {
            "success": False,
            "error": "tmux 未安装",
            "message": "请安装 tmux: brew install tmux",
        }

    # 检查 lumen
    result = subprocess.run(["which", "lumen"], capture_output=True)
    if result.returncode != 0:
        return {
            "success": False,
            "error": "lumen 未安装",
            "message": "请安装 lumen: pip install lumen",
        }

    # 检查 tmux 会话
    result = subprocess.run(["tmux", "has-session", "-t", AGP_TMUX_SESSION], capture_output=True)
    if result.returncode != 0:
        return {
            "success": False,
            "error": "tmux 会话不存在",
            "message": "请先启动 OpenCode: agp opencode",
        }

    # 获取当前工作目录
    cwd = os.getcwd()

    # 构建命令
    if file_arg:
        cmd = f"cd {file_arg} && lumen diff"
        window_name = f"diff:{os.path.basename(file_arg)}"
    else:
        cmd = "lumen diff"
        window_name = "diff"

    # 设置状态栏提示
    status_cmd = (
        f"tmux set-option -t {AGP_TMUX_SESSION}:{window_name} status-format "
        f'"#[fg=green]Ctrl+b,n#[default] 返回 | '
        f'Ctrl+b,d#[default] 关闭 | lumen: git diff"'
    )
    subprocess.run(status_cmd, shell=True, capture_output=True)

    # 创建新窗口并执行 lumen
    subprocess.run(f"tmux new-window -t {AGP_TMUX_SESSION} -n '{window_name}'", capture_output=True)
    subprocess.run(
        f"tmux send-keys -t {AGP_TMUX_SESSION}:{window_name} 'cd {cwd}' C-m", capture_output=True
    )
    subprocess.run(
        f"tmux send-keys -t {AGP_TMUX_SESSION}:{window_name} '{cmd}' C-m", capture_output=True
    )

    return {
        "success": True,
        "message": f"✅ diff 面板已创建: {window_name}",
        "details": {
            "window": window_name,
            "command": cmd,
            "shortcuts": {
                "next_window": "Ctrl+b, n",
                "close_window": "Ctrl+b, d",
                "attach_tmux": "tmux attach -t " + AGP_TMUX_SESSION,
            },
        },
    }


async def _cmd_status() -> Dict[str, Any]:
    """执行 /status 命令"""
    # 检查端口
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.settimeout(1)
    try:
        sock.connect((AGP_HOST, AGP_PORT))
        running = True
    except socket.error:
        running = False
    finally:
        sock.close()

    if running:
        # 获取详细状态
        import websockets
        import asyncio
        import json

        async def get_status():
            async with websockets.connect(
                f"ws://{AGP_HOST}:{AGP_PORT}", open_timeout=2, close_timeout=2
            ) as ws:
                await ws.send(json.dumps({"action": "status"}))
                return json.loads(await asyncio.wait_for(ws.recv(), timeout=2))

        try:
            status = asyncio.run(get_status())
            return {
                "success": True,
                "message": "✅ AGP 守护进程正在运行",
                "details": {
                    "status": status.get("status"),
                    "sessions": status.get("session_count", 0),
                    "connections": status.get("connections", 0),
                },
            }
        except Exception:
            return {"success": True, "message": "✅ AGP 守护进程正在运行（端口已开放）"}
    else:
        return {"success": False, "error": "AGP 守护进程未运行", "message": "请运行: agp start"}


async def _cmd_logs(args: list) -> Dict[str, Any]:
    """执行 /logs 命令"""
    if not args:
        return {"success": False, "error": "缺少日志文件路径", "message": "用法: /logs <log_file>"}

    log_file = args[0]

    if not os.path.exists(log_file):
        return {
            "success": False,
            "error": f"文件不存在: {log_file}",
            "message": "请检查日志文件路径",
        }

    # 创建日志监控窗口
    window_name = f"logs:{os.path.basename(log_file)}"

    status_cmd = (
        f"tmux set-option -t {AGP_TMUX_SESSION}:{window_name} status-format "
        f'"#[fg=yellow]tail -f {os.path.basename(log_file)}#[default] | Ctrl+b,d 关闭"'
    )
    subprocess.run(status_cmd, shell=True, capture_output=True)

    subprocess.run(f"tmux new-window -t {AGP_TMUX_SESSION} -n '{window_name}'", capture_output=True)
    subprocess.run(
        f"tmux send-keys -t {AGP_TMUX_SESSION}:{window_name} 'tail -f {log_file}' C-m",
        capture_output=True,
    )

    return {
        "success": True,
        "message": f"✅ 日志监控已启动: {log_file}",
        "details": {"window": window_name, "shortcuts": {"close_window": "Ctrl+b, d"}},
    }


async def _cmd_interactive(args: list) -> Dict[str, Any]:
    """执行 /interactive 命令"""
    command = args[0] if args else None

    window_name = "interactive"

    status_cmd = (
        f"tmux set-option -t {AGP_TMUX_SESSION}:{window_name} status-format "
        f'"#[fg=cyan]交互式终端#[default] | Ctrl+b,d 关闭 | 输入 exit 退出"'
    )
    subprocess.run(status_cmd, shell=True, capture_output=True)

    subprocess.run(f"tmux new-window -t {AGP_TMUX_SESSION} -n '{window_name}'", capture_output=True)

    if command:
        subprocess.run(
            f"tmux send-keys -t {AGP_TMUX_SESSION}:{window_name} '{command}' C-m",
            capture_output=True,
        )

    return {
        "success": True,
        "message": "✅ 交互式终端已创建",
        "details": {
            "window": window_name,
            "command": command,
            "shortcuts": {"close_window": "Ctrl+b, d", "send_exit": "输入 exit 然后回车"},
        },
    }


async def _cmd_sessions() -> Dict[str, Any]:
    """执行 /sessions 命令"""
    result = subprocess.run(
        ["tmux", "list-sessions", "-F", "#{session_name}"], capture_output=True, text=True
    )

    if result.returncode == 0 and result.stdout:
        sessions = result.stdout.strip().split("\n")
        return {
            "success": True,
            "message": "✅ tmux 会话列表",
            "details": {"sessions": sessions, "current": AGP_TMUX_SESSION in sessions},
        }
    else:
        return {"success": True, "message": "暂无 tmux 会话", "details": {"sessions": []}}


# ============================================================================
# 辅助函数
# ============================================================================


def _ensure_daemon():
    """确保 AGP 守护进程正在运行"""
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.settimeout(1)
    try:
        sock.connect((AGP_HOST, AGP_PORT))
        # 端口已开放，守护进程已在运行
        return True
    except socket.error:
        pass
    finally:
        sock.close()

    # 尝试启动守护进程
    try:
        result = subprocess.run(["agp", "start"], capture_output=True, timeout=5)
        return result.returncode == 0
    except Exception:
        return False


# 导出插件类
plugin = AGPPlugin
