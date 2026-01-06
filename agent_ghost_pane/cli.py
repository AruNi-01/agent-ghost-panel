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
def start(config: Optional[Path], api_host: str, api_port: int):
    """启动 AGP 守护进程"""
    click.echo("🚀 启动 Agent Ghost Panel...")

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
    import json

    click.echo("📋 会话列表")

    # 检查端口
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.settimeout(1)
    try:
        sock.connect((api_host, api_port))
    except socket.error:
        click.echo("❌ 守护进程未运行")
        return
    finally:
        sock.close()

    import asyncio
    import websockets

    async def list_sessions():
        try:
            async with websockets.connect(
                f"ws://{api_host}:{api_port}", open_timeout=2, close_timeout=2
            ) as ws:
                await ws.send(json.dumps({"action": "list_sessions"}))
                response = json.loads(await asyncio.wait_for(ws.recv(), timeout=2))
                sessions = response.get("sessions", [])
                if sessions:
                    for s in sessions:
                        click.echo(f"  • {s['session_name']} ({s['agent_type']})")
                else:
                    click.echo("  暂无会话")
        except Exception:
            click.echo("  (守护进程正在运行)")

    asyncio.run(list_sessions())


# ============================================================================
# 安装命令
# ============================================================================


@cli.command()
@click.argument("agent_type", type=click.Choice(["opencode", "claude-code", "codex"]))
@click.option("--output", "-o", type=Path, help="输出文件路径")
def install(agent_type: str, output: Optional[Path]):
    """安装 Agent 集成"""
    click.echo(f"🔧 安装 {agent_type} 集成...")
    click.echo("")

    if agent_type == "opencode":
        _install_opencode()
    elif agent_type == "claude-code":
        _install_claude_code(output)
    elif agent_type == "codex":
        _install_codex(output)

    click.echo("")
    click.echo("✅ 安装完成！")


def _install_opencode():
    """安装 OpenCode 集成"""
    import json
    import shutil
    import subprocess

    # 插件源目录
    plugin_src = Path(__file__).parent.parent / "plugins" / "opencode"

    # 插件目标目录
    plugin_dst = Path.home() / ".opencode" / "plugins" / PLUGIN_NPM_PACKAGE

    # 获取 npm 最新版本
    click.echo(f"🔍 检查 {PLUGIN_NPM_PACKAGE} 版本...")
    result = subprocess.run(
        ["npm", "view", PLUGIN_NPM_PACKAGE, "version"], capture_output=True, text=True
    )
    npm_version = result.stdout.strip() if result.returncode == 0 else None

    # 获取本地版本
    local_version = None
    if (plugin_dst / "package.json").exists():
        with open(plugin_dst / "package.json", "r") as f:
            local_pkg = json.load(f)
            local_version = local_pkg.get("version")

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
        return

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
                    click.echo("   ✅ 会话已创建")
                else:
                    click.echo(f"   ✅ 使用现有 tmux 会话: {session}")

    # 3. 启动 OpenCode
    click.echo("")
    click.echo("📦 启动 OpenCode...")

    if tmux and not os.environ.get("TMUX"):
        # 在新 tmux 窗口启动 OpenCode
        cmd = f"tmux new-window -t {session} -n 'opencode' && "
        cmd += f"tmux send-keys -t {session} 'cd {os.getcwd()} && opencode' C-m"

        subprocess.run(cmd, shell=True)
        click.echo(f"   ✅ OpenCode 已在 tmux 新窗口启动")
        click.echo(f"   窗口名称: opencode")
        click.echo("")
        click.echo("🔧 tmux 操作:")
        click.echo("   Ctrl+b, n    # 下一个窗口")
        click.echo("   Ctrl+b, p    # 上一个窗口")
        click.echo("   Ctrl+b, 0    # 切换到 OpenCode 窗口")
        click.echo("")

        # 启动 tmux attach
        click.echo("🎯 附加到 tmux 会话...")
        subprocess.run(["tmux", "attach-session", "-t", session])
    else:
        # 直接启动 OpenCode
        subprocess.run(["opencode"])
        click.echo("   OpenCode 已关闭")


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
    """在 tmux 新窗口显示 git diff（使用 lumen）"""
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
        cmd = f"cd {file} && lumen diff"
    else:
        cmd = "lumen diff"

    # 设置状态栏显示操作提示
    status_cmd = (
        f"tmux set-option -t {session}:{window} status-format "
        f"'#[fg=green]Ctrl+b,n#[default] 查看 #[fg=yellow]OpenCode#[default] | "
        f"Ctrl+b,d#[default] 关闭此窗口'"
    )
    subprocess.run(status_cmd, shell=True, capture_output=True)

    # 创建新窗口并执行 lumen
    subprocess.run(f"tmux new-window -t {session} -n '{window}'", capture_output=True)
    subprocess.run(
        f"tmux send-keys -t {session}:{window} 'cd {os.getcwd()}' C-m", capture_output=True
    )
    subprocess.run(f"tmux send-keys -t {session}:{window} '{cmd}' C-m", capture_output=True)

    click.echo("✅ diff 面板已创建")
    click.echo(f"   窗口名称: {window}")
    click.echo("")
    click.echo("🔧 tmux 操作:")
    click.echo(f"   Ctrl+b, n    # 切换到 diff 窗口")
    click.echo(f"   Ctrl+b, d    # 关闭 diff 窗口")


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
