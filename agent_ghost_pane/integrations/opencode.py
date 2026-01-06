"""OpenCode 集成模块"""

from typing import Dict, Any, Optional
from dataclasses import dataclass


@dataclass
class OpenCodeConfig:
    """OpenCode 配置"""

    custom_tools_path: Optional[str] = None
    api_endpoint: str = "http://127.0.0.1:8765"
    auto_attach: bool = True


class OpenCodeIntegration:
    """OpenCode 集成类"""

    def __init__(self, config: Optional[OpenCodeConfig] = None):
        self.config = config or OpenCodeConfig()
        self._ghost_tools = []

    def get_tool_definition(self) -> Dict[str, Any]:
        """获取 Ghost 工具定义"""
        return {
            "name": "ghost_panel",
            "description": "Control tmux panels for enhanced terminal interaction",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "action": {
                        "type": "string",
                        "enum": [
                            "execute",
                            "capture",
                            "split",
                            "switch",
                            "monitor",
                            "create_diff",
                            "create_logs",
                        ],
                        "description": "The action to perform",
                    },
                    "target_pane": {
                        "type": "string",
                        "description": "Target pane ID (e.g., '%main', '%side')",
                    },
                    "command": {"type": "string", "description": "Command to execute"},
                    "options": {"type": "object", "description": "Additional options"},
                },
                "required": ["action"],
            },
        }

    def generate_custom_tool_code(self) -> str:
        """生成 OpenCode 自定义工具代码"""
        return '''"""
Ghost Panel Tool - OpenCode Custom Tool
将此文件保存到 OpenCode 的自定义工具目录
"""

import json
import requests
from typing import Any, Dict

class GhostPanelTool:
    name = "ghost_panel"
    description = "Control tmux panels for enhanced terminal interaction"
    
    def __init__(self, api_endpoint: str = "http://127.0.0.1:8765"):
        self.api_endpoint = api_endpoint
    
    def __call__(self, action: str, target_pane: str = None, command: str = None, options: Dict = None) -> Any:
        """Execute ghost panel action"""
        
        payload = {
            "action": action,
            "target_pane": target_pane,
            "command": command,
            "options": options or {}
        }
        
        try:
            response = requests.post(
                f"{self.api_endpoint}/api/v1/execute",
                json=payload,
                timeout=30
            )
            return response.json()
        except Exception as e:
            return {"error": str(e)}

# 注册工具
ghost_panel = GhostPanelTool()
'''

    def install(self, output_path: str = "./ghost_tool.py"):
        """安装自定义工具"""
        code = self.generate_custom_tool_code()
        with open(output_path, "w") as f:
            f.write(code)
        print(f"✅ OpenCode 工具已保存到: {output_path}")
        print("请将此文件添加到 OpenCode 的自定义工具目录")

    async def call_api(self, action: str, **kwargs) -> Dict[str, Any]:
        """调用 Ghost API"""
        import aiohttp

        async with aiohttp.ClientSession() as session:
            async with session.post(
                f"{self.config.api_endpoint}/api/v1/execute",
                json={"action": action, **kwargs},
                timeout=aiohttp.ClientTimeout(total=30),
            ) as response:
                return await response.json()
