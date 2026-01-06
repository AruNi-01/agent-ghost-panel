"""Claude Code 集成模块"""

from typing import Dict, Any, Optional
from dataclasses import dataclass


@dataclass
class ClaudeCodeConfig:
    """Claude Code 配置"""

    mcp_server_path: Optional[str] = None
    api_endpoint: str = "http://127.0.0.1:8765"
    auto_attach: bool = True


class ClaudeCodeIntegration:
    """Claude Code 集成类"""

    def __init__(self, config: Optional[ClaudeCodeConfig] = None):
        self.config = config or ClaudeCodeConfig()

    def get_mcp_server_script(self) -> str:
        """生成 MCP Server 脚本"""
        return '''#!/usr/bin/env python3
"""
Ghost Panel MCP Server - Claude Code 集成
Usage: python ghost_mcp_server.py
"""

import asyncio
import json
import subprocess
from typing import Dict, Any, Optional
import sys

# 添加项目路径
sys.path.insert(0, '/path/to/agent-ghost-pane')

from src.api.gateway import APIGateway
from src.core.config import Config

class GhostMCPServer:
    """Ghost Panel MCP Server"""
    
    def __init__(self):
        self.gateway = None
    
    async def start(self):
        """启动 MCP Server"""
        # 初始化配置
        config = Config()
        
        # 初始化 API Gateway
        # 注意：需要提前启动 ghost daemon
        print("Ghost Panel MCP Server 已启动")
        print("请确保 ghost daemon 正在运行")
    
    async def handle_tool_call(self, name: str, arguments: Dict) -> Any:
        """处理工具调用"""
        
        if name == "ghost_execute":
            return await self._execute_command(
                arguments.get("command"),
                arguments.get("pane_id")
            )
        elif name == "ghost_capture":
            return await self._capture_pane(
                arguments.get("pane_id")
            )
        elif name == "ghost_split":
            return await self._split_pane(
                arguments.get("direction"),
                arguments.get("command")
            )
        else:
            return {"error": f"Unknown tool: {name}"}
    
    async def _execute_command(self, command: str, pane_id: str) -> Dict:
        """执行命令"""
        # 调用 Ghost API
        return {"result": "Command executed"}
    
    async def _capture_pane(self, pane_id: str) -> Dict:
        """捕获面板"""
        return {"output": "Pane content"}
    
    async def _split_pane(self, direction: str, command: str) -> Dict:
        """分割面板"""
        return {"pane_id": "%new"}

async def main():
    server = GhostMCPServer()
    await server.start()

if __name__ == "__main__":
    asyncio.run(main())
'''

    def install_mcp_server(self, output_path: str = "./ghost_mcp_server.py"):
        """安装 MCP Server"""
        code = self.get_mcp_server_script()
        with open(output_path, "w") as f:
            f.write(code)

        import os

        os.chmod(output_path, 0o755)

        print(f"✅ Claude Code MCP Server 已保存到: {output_path}")
        print("使用方式: python ghost_mcp_server.py")

    def generate_claude_code_json(self) -> Dict[str, Any]:
        """生成 Claude Code MCP 配置"""
        return {
            "mcpServers": {
                "ghost-panel": {
                    "command": "python",
                    "args": ["/path/to/ghost_mcp_server.py"],
                    "env": {},
                }
            }
        }
