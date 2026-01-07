#!/usr/bin/env python3
"""CLI 入口模块 - Agent Ghost Panel"""

import asyncio
import os
import shutil
import socket
import subprocess
import sys
from pathlib import Path
from typing import Optional

import click

from .core.config import Config
from .core.daemon import GhostDaemon

# OpenCode 插件 NPM 包名
PLUGIN_NPM_PACKAGE = "opencode-agent-ghost-panel"


@click.group()
def cli():
    """AGP - Agent Ghost Panel 终端多路复用框架"""
    pass


# ============================================================================
# 基础命令
# ============================================================================


@cli.command()
@click.option("--config", "-c", type=Path, help="配置文件路径")
@click.option("--api-host", default="127.0.0.1", help="API 主机地址")
@click.option("--api-port", "-p", default=8765, help="API 端口")
@click.option("--foreground", "-f", is_flag=True, default=False, help="在前台运行")
def start(config: Optional[Path], api_host: str, api_port: int, foreground: bool):
    """启动 AGP 守护进程"""
    # Check if already running
    if _is_port_open(api_port):
        click.echo(f"⚠️  AGP 守护进程已在运行 (端口 {api_port})")
        return

    if not foreground:
        click.echo("🚀 启动 Agent Ghost Panel (后台模式)...")

        # Build command for background process
        cmd = [sys.executable, "-m", "agent_ghost_pane", "start", "--foreground"]
        if config:
            cmd.extend(["--config", str(config)])
        cmd.extend(["--api-host", api_host])
        cmd.extend(["--api-port", str(api_port)])

        # Spawn detached process
        subprocess.Popen(
            cmd,
            start_new_session=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            stdin=subprocess.DEVNULL
        )
        click.echo(f"✅ 守护进程已启动 (后台)")
        click.echo(f"   API: http://{api_host}:{api_port}")
        return

    # Foreground execution (existing logic)
    click.echo("🚀 启动 Agent Ghost Panel (前台模式)...")

    cfg = Config()
    if config:
        cfg = Config.load(config)

    cfg.api_host = api_host
    cfg.api_port = api_port

    daemon = GhostDaemon(cfg)
    try:
        asyncio.run(daemon.start())
    except KeyboardInterrupt:
        click.echo("\n👋 收到中断信号，正在停止...")


@cli.command()
@click.option("--config", "-c", type=Path, help="配置文件路径")
@click.option("--api-host", default="127.0.0.1", help="API 主机地址")
@click.option("--api-port", "-p", default=8765, help="API 端口")
@click.option("--foreground", "-f", is_flag=True, default=False, help="在前台运行")
@click.pass_context
def restart(ctx, config: Optional[Path], api_host: str, api_port: int, foreground: bool):
    """重启 AGP 守护进程"""
    click.echo("🔄 正在重启 AGP...")

    # Invoke stop
    ctx.invoke(stop)

    # Wait for shutdown
    import time
    time.sleep(1)

    # Invoke start
    ctx.invoke(start, config=config, api_host=api_host, api_port=api_port, foreground=foreground)


@cli.command()
def stop():
    """停止 AGP 守护进程"""
    click.echo("🛑 停止 AGP 守护进程...")
    # 查找并终止进程
    result = subprocess.run(["pgrep", "-f", "agp start"], capture_output=True)
    if result.returncode == 0:
        pids = result.stdout.decode().strip().split("\n")
        for pid in pids:
            if pid:
                try:
                    subprocess.run(["kill", pid.strip()])
                except Exception:
                    pass
        click.echo("✅ 守护进程已停止")
    else:
        click.echo("未找到运行的守护进程")


@cli.command()
@click.option("--api-host", default="127.0.0.1", help="API 主机地址")
@click.option("--api-port", "-p", default=8765, help="API 端口")
def status(api_host: str, api_port: int):
    """查看 AGP 状态"""
    import json

    click.echo("📊 AGP 状态")

    # 检查端口
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.settimeout(1)
    try:
        sock.connect((api_host, api_port))
    except socket.error:
        click.echo("❌ 守护进程未运行")
        click.echo("请运行: agp start")
        return
    finally:
        sock.close()

    # 获取详细信息
    import asyncio
    import websockets

    async def check_status():
        try:
            async with websockets.connect(
                f"ws://{api_host}:{api_port}", open_timeout=2, close_timeout=2
            ) as ws:
                await ws.send(json.dumps({"action": "status"}))
                response = json.loads(await asyncio.wait_for(ws.recv(), timeout=2))
                if response.get("status") == "running":
                    click.echo("✅ 守护进程正在运行")
                    click.echo(f"   会话数量: {response.get('session_count', 0)}")
                    click.echo(f"   API 端点: ws://{api_host}:{api_port}")
                else:
                    click.echo("⚠️  守护进程状态异常")
        except Exception:
            click.echo("✅ 守护进程正在运行（端口已开放）")

    asyncio.run(check_status())


@cli.command()
@click.option("--api-host", default="127.0.0.1", help="API 主机地址")
@click.option("--api-port", "-p", default=8765, help="API 端口")
def sessions(api_host: str, api_port: int):
    """列出所有会话"""
    import subprocess

    click.echo("📋 Tmux 会话列表")
    click.echo("")

    # 直接使用 tmux 命令列出会话
    result = subprocess.run(
        ["tmux", "list-sessions", "-F", "#{session_name}:#{session_windows}:#{session_attached}"],
        capture_output=True,
        text=True
    )

    if result.returncode != 0:
        click.echo("  暂无 tmux 会话")
        return

    sessions_list = result.stdout.strip().split("\n")
    if not sessions_list or sessions_list == [""]:
        click.echo("  暂无 tmux 会话")
        return

    for session_info in sessions_list:
        parts = session_info.split(":")
        if len(parts) >= 3:
            name, windows, attached = parts[0], parts[1], parts[2]
            status = "🟢 attached" if attached == "1" else "⚪ detached"
            is_agp = "🤖 " if name.startswith("agp-") else "   "
            click.echo(f"  {is_agp}{name} ({windows} 窗口) - {status}")
        else:
            click.echo(f"  • {session_info}")

    # 显示 AGP 相关会话的详细信息
    click.echo("")
    agp_sessions = [s.split(":")[0] for s in sessions_list if s.startswith("agp-")]
    if agp_sessions:
        click.echo("📋 AGP 会话窗口详情:")
        for session_name in agp_sessions:
            click.echo(f"  [{session_name}]")
            windows_result = subprocess.run(
                ["tmux", "list-windows", "-t", session_name, "-F", "    #{window_index}: #{window_name}"],
                capture_output=True,
                text=True
            )
            if windows_result.returncode == 0:
                click.echo(windows_result.stdout.rstrip())


# ============================================================================
# 安装命令
# ============================================================================


@cli.command()
@click.argument("agent_type", type=click.Choice(["opencode", "claude-code", "codex"]))
@click.option("--output", "-o", type=Path, help="输出文件路径")
@click.option("--local", "-l", is_flag=True, help="使用本地源码（开发模式，创建软链接）")
def install(agent_type: str, output: Optional[Path], local: bool):
    """安装 Agent 集成"""
    click.echo(f"🔧 安装 {agent_type} 集成...")
    if local:
        click.echo("   📍 开发模式：使用本地源码")
    click.echo("")

    if agent_type == "opencode":
        _install_opencode(local=local)
    elif agent_type == "claude-code":
        _install_claude_code(output)
    elif agent_type == "codex":
        _install_codex(output)

    click.echo("")
    click.echo("✅ 安装完成！")


def _install_opencode(local: bool = False):
    """安装 OpenCode 集成"""
    import json
    import shutil
    import subprocess

    # 插件源目录
    plugin_src = Path(__file__).parent.parent / "plugins" / "opencode"

    # 插件目标目录
    plugin_dst = Path.home() / ".opencode" / "plugins" / PLUGIN_NPM_PACKAGE

    # 开发模式：使用软链接
    if local:
        click.echo("🔗 创建软链接（开发模式）...")

        if not plugin_src.exists():
            click.echo(f"   ❌ 源目录不存在: {plugin_src}")
            return

        # 确保父目录存在
        plugin_dst.parent.mkdir(parents=True, exist_ok=True)

        # 删除现有目录或链接
        if plugin_dst.is_symlink():
            plugin_dst.unlink()
            click.echo("   🔄 移除旧软链接")
        elif plugin_dst.exists():
            shutil.rmtree(plugin_dst)
            click.echo("   🔄 移除旧目录")

        # 创建软链接
        plugin_dst.symlink_to(plugin_src)
        click.echo(f"   ✅ 已链接: {plugin_dst} -> {plugin_src}")

        # 安装 npm 依赖（在源目录）
        click.echo("")
        click.echo("📦 安装 npm 依赖...")
        result = subprocess.run(["npm", "install"], cwd=plugin_src, capture_output=True)
        if result.returncode == 0:
            click.echo("   ✅ npm 依赖已安装")
        else:
            click.echo(f"   ⚠️  npm 安装失败: {result.stderr.decode()}")

        # 注册插件
        click.echo("")
        click.echo("📝 注册插件到 OpenCode 配置...")
        _register_opencode_plugin()

        click.echo("")
        click.echo("💡 开发模式已启用：")
        click.echo(f"   修改源码: {plugin_src / 'index.js'}")
        click.echo("   修改后重启 opencode 即可生效")
        return

    # 正常模式：复制文件
    # 获取 npm 最新版本
    click.echo(f"🔍 检查 {PLUGIN_NPM_PACKAGE} 版本...")
    result = subprocess.run(
        ["npm", "view", PLUGIN_NPM_PACKAGE, "version"], capture_output=True, text=True
    )
    npm_version = result.stdout.strip() if result.returncode == 0 else None

    # 获取本地版本
    local_version = None
    if plugin_dst.exists() and not plugin_dst.is_symlink() and (plugin_dst / "package.json").exists():
        with open(plugin_dst / "package.json", "r") as f:
            local_pkg = json.load(f)
            local_version = local_pkg.get("version")
    elif plugin_dst.is_symlink():
        click.echo("   ⚠️  当前使用开发模式（软链接），切换到正常模式...")
        plugin_dst.unlink()

    # 显示版本信息
    if npm_version:
        click.echo(f"   📦 npm 最新版本: {npm_version}")
        if local_version:
            if local_version == npm_version:
                click.echo(f"   ✅ 本地版本: {local_version} (已是最新)")
            else:
                click.echo(f"   🔄 本地版本: {local_version} (有更新)")
        else:
            click.echo(f"   🆕 本地版本: 未安装")
    else:
        click.echo(f"   ⚠️  无法获取 npm 版本信息")
        local_version = "unknown"

    # 检查是否需要更新
    needs_update = npm_version and local_version != npm_version

    # 复制插件（首次安装或需要更新时）
    if plugin_src.exists():
        if not plugin_dst.exists() or needs_update:
            click.echo("")
            if needs_update:
                click.echo(f"📦 更新插件到 v{npm_version}...")
            else:
                click.echo("📦 安装插件...")
            plugin_dst.parent.mkdir(parents=True, exist_ok=True)
            if plugin_dst.exists():
                shutil.rmtree(plugin_dst)
            shutil.copytree(plugin_src, plugin_dst)
            click.echo(f"   → {plugin_dst}")

            # 安装 npm 依赖
            click.echo("")
            click.echo("📦 安装 npm 依赖...")
            result = subprocess.run(["npm", "install"], cwd=plugin_dst, capture_output=True)
            if result.returncode == 0:
                click.echo("   ✅ npm 依赖已安装")
            else:
                click.echo(f"   ⚠️  npm 安装失败: {result.stderr.decode()}")

            # 清理旧 Python 文件
            click.echo("")
            click.echo("🧹 清理旧文件...")
            old_files = ["__init__.py", "plugin.json"]
            cleaned = []
            for f in old_files:
                old_file = plugin_dst / f
                if old_file.exists():
                    old_file.unlink()
                    cleaned.append(f)
            if cleaned:
                click.echo(f"   ✅ 已清理: {', '.join(cleaned)}")
            else:
                click.echo("   无需清理")

            # 注册插件到 OpenCode 配置
            click.echo("")
            click.echo("📝 注册插件到 OpenCode 配置...")
            _register_opencode_plugin()
        else:
            click.echo("")
            click.echo("✅ 插件已是最新版本，跳过安装")
    else:
        click.echo("❌ 插件目录不存在")
        return

    # 检查 lumen 是否安装
    click.echo("")
    click.echo("🔍 检查 lumen...")
    result = subprocess.run(["which", "lumen"], capture_output=True)
    if result.returncode != 0:
        click.echo("   lumen 未安装，尝试安装...")
        subprocess.run(["pip", "install", "lumen"], capture_output=True)
        result = subprocess.run(["which", "lumen"], capture_output=True)
        if result.returncode == 0:
            click.echo("   ✅ lumen 已安装")
        else:
            click.echo("   ⚠️  lumen 安装失败，请手动安装: pip install lumen")
    else:
        click.echo(f"   ✅ lumen 已安装: {result.stdout.decode().strip()}")

    # 检查 tmux
    click.echo("")
    click.echo("🔍 检查 tmux...")
    result = subprocess.run(["which", "tmux"], capture_output=True)
    if result.returncode != 0:
        click.echo("   ⚠️  tmux 未安装")
    else:
        click.echo(f"   ✅ tmux 已安装")

    # 检查 opencode
    click.echo("")
    click.echo("🔍 检查 opencode...")
    result = subprocess.run(["which", "opencode"], capture_output=True)
    if result.returncode != 0:
        click.echo("   ⚠️  opencode 未安装，请先安装 OpenCode")
    else:
        click.echo(f"   ✅ opencode 已安装")

    click.echo("")
    click.echo("📖 使用方法:")
    click.echo("   agp opencode    # 启动 OpenCode + AGP")
    click.echo("   agp start       # 仅启动 AGP 守护进程")


def _register_opencode_plugin():
    """将 AGP 插件注册到 OpenCode 配置"""
    import json
    import shutil as _shutil

    config_path = Path.home() / ".config" / "opencode" / "opencode.json"
    plugin_name = PLUGIN_NPM_PACKAGE

    # 读取现有配置
    if not config_path.exists():
        click.echo("   ⚠️  OpenCode 配置文件不存在")
        return

    try:
        with open(config_path, "r") as f:
            config = json.load(f)
    except json.JSONDecodeError as e:
        click.echo(f"   ⚠️  配置文件格式错误: {e}")
        return

    # 获取插件列表
    plugins = config.get("plugin", [])

    # 检查是否已注册
    if plugin_name in plugins:
        click.echo(f"   ✅ 插件已注册: {plugin_name}")
    else:
        # 添加插件
        plugins.append(plugin_name)
        config["plugin"] = plugins

        # 备份原配置
        backup_path = config_path.with_suffix(".json.bak")
        _shutil.copy(config_path, backup_path)

        # 写入新配置
        with open(config_path, "w") as f:
            json.dump(config, f, indent=2)

        click.echo(f"   ✅ 插件已注册: {plugin_name}")
        click.echo(f"   📄 配置文件: {config_path}")
        click.echo(f"   💾 已备份: {backup_path}")

    # 创建 slash commands
    click.echo("")
    click.echo("📝 创建 slash commands...")
    _create_opencode_commands()


def _create_opencode_commands():
    """在 .opencode/command/ 目录下创建 AGP slash commands"""
    # 项目级别的 command 目录
    project_cmd_dir = Path.cwd() / ".opencode" / "command"
    # 全局级别的 command 目录
    global_cmd_dir = Path.home() / ".config" / "opencode" / "command"

    # 优先使用项目级别，如果不存在则使用全局级别
    cmd_dir = project_cmd_dir if project_cmd_dir.parent.exists() else global_cmd_dir
    cmd_dir.mkdir(parents=True, exist_ok=True)

    # 定义 slash commands
    commands = {
        "agp-diff.md": """Show git diff in a new tmux window with syntax highlighting.

/agp-diff

use agp-diff tool to display git diff.
""",
        "agp-status.md": """Check AGP daemon status.

/agp-status

use agp-status tool.
""",
        "agp-logs.md": """Monitor log files in real-time.

/agp-logs

use agp-logs tool.
""",
        "agp-interactive.md": """Open an interactive terminal.

/agp-interactive

use agp-interactive tool.
""",
        "agp-sessions.md": """List all tmux sessions.

/agp-sessions

use agp-sessions tool.
""",
        "agp-wind-back.md": """Switch to the previous tmux window.

/agp-wind-back

use agp-wind-back tool.
""",
        "agp-wind-forward.md": """Switch to the next tmux window.

/agp-wind-forward

use agp-wind-forward tool.
"""
    }

    created = []
    updated = []

    for cmd_file, content in commands.items():
        cmd_path = cmd_dir / cmd_file
        if cmd_path.exists():
            # 检查内容是否相同
            with open(cmd_path, "r") as f:
                if f.read() == content:
                    continue
            updated.append(cmd_file)
        else:
            created.append(cmd_file)

        with open(cmd_path, "w") as f:
            f.write(content)

    if created:
        click.echo(f"   ✅ 创建了 {len(created)} 个命令: {', '.join([c.replace('.md', '') for c in created])}")
    if updated:
        click.echo(f"   🔄 更新了 {len(updated)} 个命令: {', '.join([u.replace('.md', '') for u in updated])}")
    if not created and not updated:
        click.echo("   ✅ 所有命令已是最新")

    click.echo(f"   📁 命令目录: {cmd_dir}")


def _install_claude_code(output: Optional[Path]):
    """安装 Claude Code 集成"""
    from .integrations.claude_code import ClaudeCodeIntegration

    integration = ClaudeCodeIntegration()
    output_path = output or Path("ghost_mcp_server.py")
    integration.install_mcp_server(str(output_path))


def _install_codex(output: Optional[Path]):
    """安装 Codex CLI 集成"""
    from .integrations.codex import CodexIntegration

    integration = CodexIntegration()
    output_path = output or Path("ghost.sh")
    integration.install_shell_integration(str(output_path))


# ============================================================================
# OpenCode 启动命令
# ============================================================================


@cli.command()
@click.option("--tmux/--no-tmux", default=True, help="是否使用 tmux (默认: yes)")
@click.option("--session", "-s", default="agp-opencode", help="tmux 会话名称")
@click.option("--api-port", "-p", default=8765, help="API 端口")
def opencode(tmux: bool, session: str, api_port: int):
    """启动 OpenCode + AGP（自动管理 tmux）"""
    import time

    click.echo("🚀 启动 OpenCode + AGP")
    click.echo("")

    # 1. 确保 AGP 守护进程运行
    click.echo("🔧 检查 AGP 守护进程...")
    if not _is_port_open(api_port):
        click.echo("   启动 AGP 守护进程...")
        # 启动守护进程（后台）
        cfg = Config()
        cfg.api_port = api_port

        daemon = GhostDaemon(cfg)

        def run_daemon():
            asyncio.run(daemon.start())

        import threading

        thread = threading.Thread(target=run_daemon, daemon=True)
        thread.start()

        # 等待启动
        for i in range(10):
            time.sleep(0.5)
            if _is_port_open(api_port):
                break

        if _is_port_open(api_port):
            click.echo("   ✅ AGP 守护进程已启动")
        else:
            click.echo("   ⚠️  AGP 守护进程启动失败")
    else:
        click.echo("   ✅ AGP 守护进程已在运行")

    # 2. 处理 tmux
    if tmux:
        click.echo("")
        click.echo("🖥️  检查 tmux...")
        result = subprocess.run(["which", "tmux"], capture_output=True)
        if result.returncode != 0:
            click.echo("   ⚠️  tmux 未安装，将不使用 tmux")
            tmux = False
        else:
            # 检查是否在 tmux 中
            in_tmux = os.environ.get("TMUX") is not None
            if in_tmux:
                click.echo("   ✅ 已在 tmux 会话中")
            else:
                # 检查会话是否存在
                result = subprocess.run(["tmux", "has-session", "-t", session], capture_output=True)
                if result.returncode != 0:
                    click.echo(f"   创建 tmux 会话: {session}")
                    subprocess.run(["tmux", "new-session", "-d", "-s", session])
                    # 配置 tmux 状态栏
                    _configure_tmux_status_bar(session)
                    click.echo("   ✅ 会话已创建")
                else:
                    click.echo(f"   ✅ 使用现有 tmux 会话: {session}")

    # 3. 启动 OpenCode
    click.echo("")
    click.echo("📦 启动 OpenCode...")

    # 总是配置一遍状态栏，防止丢失
    if tmux:
        _configure_tmux_status_bar(session)

    if tmux and not os.environ.get("TMUX"):
        # 清理旧窗口：如果窗口数量超过 5 个，删除最旧的
        result = subprocess.run(
            ["tmux", "list-windows", "-t", session, "-F", "#{window_id}"],
            capture_output=True,
            text=True
        )
        if result.returncode == 0:
            windows = result.stdout.strip().split("\n")
            if len(windows) > 5:
                # 删除最旧的窗口（第一个）
                to_delete = windows[:-5]  # 保留最新的 5 个
                for window_id in to_delete:
                    subprocess.run(["tmux", "kill-window", "-t", window_id], capture_output=True)
                click.echo(f"   🧹 清理了 {len(to_delete)} 个旧窗口")

        # 生成时间戳格式的窗口名称
        from datetime import datetime
        window_name = datetime.now().strftime("%m%d-%H:%M:%S")

        # 在新 tmux 窗口启动 OpenCode
        cmd = f"tmux new-window -t {session} -n '{window_name}' && "
        cmd += f"tmux send-keys -t {session} 'cd {os.getcwd()} && opencode' C-m"

        subprocess.run(cmd, shell=True)
        click.echo(f"   ✅ OpenCode 已在 tmux 新窗口启动")
        click.echo(f"   窗口名称: {window_name}")
        click.echo("")
        click.echo("🔧 tmux 操作:")
        click.echo("   Ctrl+b, n    # 下一个窗口")
        click.echo("   Ctrl+b, p    # 上一个窗口")
        click.echo("   Ctrl+b, w    # 窗口列表选择")
        click.echo("")

        # 启动 tmux attach
        click.echo("🎯 附加到 tmux 会话...")
        subprocess.run(["tmux", "attach-session", "-t", session])
    else:
        # 直接启动 OpenCode
        subprocess.run(["opencode"])
        click.echo("   OpenCode 已关闭")


def _configure_tmux_status_bar(session: str):
    """配置 AGP tmux 会话的状态栏"""
    import subprocess

    # 状态栏样式配置
    # 注意：在某些 tmux 版本中，-t session 会影响全局，或者需要更明确的全局开关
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
    subprocess.run(f"tmux refresh-client -S", shell=True, capture_output=True)


def _is_port_open(port: int) -> bool:
    """检查端口是否开放"""
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.settimeout(1)
    try:
        sock.connect(("127.0.0.1", port))
        return True
    except socket.error:
        return False
    finally:
        sock.close()


# ============================================================================
# Diff 命令
# ============================================================================


@cli.command()
@click.option("--session", "-s", default="agp-opencode", help="tmux 会话名称")
@click.option("--window", "-w", default="diff", help="diff 窗口名称")
@click.option("--file", "-f", help="指定文件（默认当前目录）")
def diff(session: str, window: str, file: Optional[str]):
    """在 tmux 新窗口显示 git diff"""
    click.echo("📊 启动 diff 面板...")

    # 检查 lumen
    result = subprocess.run(["which", "lumen"], capture_output=True)
    if result.returncode != 0:
        click.echo("❌ lumen 未安装")
        click.echo("请安装: pip install lumen")
        return

    # 检查 tmux
    result = subprocess.run(["which", "tmux"], capture_output=True)
    if result.returncode != 0:
        click.echo("❌ tmux 未安装")
        return

    # 检查 tmux 会话
    result = subprocess.run(["tmux", "has-session", "-t", session], capture_output=True)
    if result.returncode != 0:
        click.echo(f"❌ tmux 会话 '{session}' 不存在")
        click.echo(f"请先运行: agp opencode")
        return

    # 构建 lumen 命令
    if file:
        lumen_cmd = f"cd {file} && lumen diff"
    else:
        lumen_cmd = "lumen diff"

    # 创建新窗口并执行 lumen
    subprocess.run(["tmux", "new-window", "-t", session, "-n", window], capture_output=True)

    # 重新配置状态栏，防止丢失
    _configure_tmux_status_bar(session)

    # 发送命令到新窗口
    target = f"{session}:{window}"
    subprocess.run(["tmux", "send-keys", "-t", target, "clear", "C-m"], capture_output=True)
    subprocess.run(["tmux", "send-keys", "-t", target, f"cd {os.getcwd()}", "C-m"], capture_output=True)
    subprocess.run(["tmux", "send-keys", "-t", target, lumen_cmd, "C-m"], capture_output=True)

    # 切换到新窗口
    try:
        subprocess.run(["tmux", "select-window", "-t", target], capture_output=True)
    except Exception:
        pass

    click.echo("✅ diff 面板已创建")
    click.echo(f"   窗口名称: {window}")
    click.echo("")
    click.echo("🔧 tmux 操作:")
    click.echo(f"   Ctrl+b, n    # 切换到 diff 窗口")
    click.echo(f"   Ctrl+b, d    # 关闭 diff 窗口")


# ============================================================================
# 窗口导航命令
# ============================================================================


@cli.group()
def wind():
    """窗口导航管理"""
    pass


@wind.command()
@click.option("--session", "-s", help="tmux 会话名称（默认当前会话）")
def back(session: str):
    """跳转到上一个窗口"""
    target = session
    if not target:
        # 尝试获取当前 session
        if os.environ.get("TMUX"):
            result = subprocess.run(["tmux", "display-message", "-p", "#S"], capture_output=True, text=True)
            target = result.stdout.strip()
        else:
            click.echo("❌ 错误：未检测到 TMUX 环境。请在 tmux 会话中运行此命令，或使用 -s 指定会话。")
            return

    subprocess.run(["tmux", "last-window", "-t", target], capture_output=True)
    click.echo(f"🔙 已在会话 '{target}' 中跳转到上一个窗口")


@wind.command()
@click.option("--session", "-s", help="tmux 会话名称（默认当前会话）")
def forward(session: str):
    """跳转到下一个窗口"""
    target = session
    if not target:
        # 尝试获取当前 session
        if os.environ.get("TMUX"):
            result = subprocess.run(["tmux", "display-message", "-p", "#S"], capture_output=True, text=True)
            target = result.stdout.strip()
        else:
            click.echo("❌ 错误：未检测到 TMUX 环境。请在 tmux 会话中运行此命令，或使用 -s 指定会话。")
            return

    subprocess.run(["tmux", "next-window", "-t", target], capture_output=True)
    click.echo(f"🔜 已在会话 '{target}' 中跳转到下一个窗口")


# ============================================================================
# 其他命令
# ============================================================================


@cli.command()
@click.argument("session_id")
def attach(session_id: str):
    """附加到会话"""
    click.echo(f"🔗 附加到会话 {session_id}...")
    subprocess.run(["tmux", "attach-session", "-t", session_id])


@cli.command()
@click.argument("session_id")
def destroy(session_id: str):
    """销毁会话"""
    click.echo(f"💀 销毁会话 {session_id}...")
    subprocess.run(["tmux", "kill-session", "-t", session_id])
    click.echo("✅ 会话已销毁")


@cli.command()
def version():
    """显示版本"""
    from . import __version__

    click.echo(f"AGP v{__version__}")


def main():
    """主入口"""
    cli()


if __name__ == "__main__":
    main()
