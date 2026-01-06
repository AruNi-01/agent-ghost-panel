"""Codex CLI 集成模块"""

from typing import Dict, Any, Optional
from dataclasses import dataclass
import json


@dataclass
class CodexConfig:
    """OpenAI Codex 配置"""

    api_endpoint: str = "http://127.0.0.1:8765"
    auto_attach: bool = True
    default_shell: str = "bash"


class CodexIntegration:
    """Codex CLI 集成类"""

    def __init__(self, config: Optional[CodexConfig] = None):
        self.config = config or CodexConfig()

    def get_shell_integration(self) -> str:
        """生成 Shell 集成脚本"""
        return """#!/bin/bash
# Ghost Panel Shell Integration - Codex CLI
# 添加到 ~/.bashrc 或 ~/.zshrc

# 设置环境变量
export GHOST_API_ENDPOINT="http://127.0.0.1:8765"

# Ghost Panel 命令
ghost-start() {
    python -m ghost.daemon
}

ghost-status() {
    curl -s "$GHOST_API_ENDPOINT/api/v1/status" | jq .
}

ghost-sessions() {
    curl -s "$GHOST_API_ENDPOINT/api/v1/sessions" | jq .
}

ghost-logs() {
    curl -s "$GHOST_API_ENDPOINT/api/v1/logs" | jq .
}

# Tab 补全（可选）
"""

    def get_python_wrapper(self) -> str:
        """生成 Python 包装器"""
        return '''#!/usr/bin/env python3
"""
Ghost Panel Wrapper - Codex CLI 集成
Usage: python ghost_wrapper.py --agent codex
"""

import subprocess
import sys
import os

# 添加项目路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from src.core.config import Config
from src.core.daemon import GhostDaemon

class GhostWrapper:
    """Ghost Panel 包装器"""
    
    def __init__(self, agent_type: str = "codex"):
        self.agent_type = agent_type
        self.config = Config()
    
    async def start_agent(self, agent_command: str):
        """启动 Agent 并连接到 Ghost"""
        # 启动 Ghost Daemon
        daemon = GhostDaemon(self.config)
        await daemon.start()
        
        # 启动 Agent
        process = await asyncio.create_subprocess_shell(
            agent_command,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE
        )
        
        # 等待进程完成
        await process.wait()
        
        # 停止 Daemon
        daemon.stop()
    
    def run(self):
        """运行包装器"""
        agent_commands = {
            "codex": "openai-codex",
            "opencode": "opencode",
            "aider": "aider"
        }
        
        command = agent_commands.get(self.agent_type)
        if not command:
            print(f"Unknown agent type: {self.agent_type}")
            sys.exit(1)
        
        # 运行
        asyncio.run(self.start_agent(command))

if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description="Ghost Panel Wrapper")
    parser.add_argument("--agent", choices=["codex", "opencode", "aider"], 
                       default="codex", help="Agent type")
    args = parser.parse_args()
    
    wrapper = GhostWrapper(args.agent)
    wrapper.run()
'''

    def install_shell_integration(self, output_path: str = "./ghost.sh"):
        """安装 Shell 集成"""
        code = self.get_shell_integration()
        with open(output_path, "w") as f:
            f.write(code)

        import os

        os.chmod(output_path, 0o644)

        print(f"✅ Shell 集成脚本已保存到: {output_path}")
        print(f"请添加以下内容到 ~/.bashrc 或 ~/.zshrc:")
        print(f"  source {os.path.abspath(output_path)}")

    def install_python_wrapper(self, output_path: str = "./ghost_wrapper.py"):
        """安装 Python 包装器"""
        code = self.get_python_wrapper()
        with open(output_path, "w") as f:
            f.write(code)

        import os

        os.chmod(output_path, 0o755)

        print(f"✅ Python 包装器已保存到: {output_path}")
