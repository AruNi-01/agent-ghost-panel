"""MCP 协议桥接模块"""

from typing import Dict, Any, Optional, Callable
from dataclasses import dataclass, field
from enum import Enum


class ToolCategory(Enum):
    """工具类别"""

    FILESYSTEM = "filesystem"
    TERMINAL = "terminal"
    NETWORK = "network"
    DATABASE = "database"
    VERSION_CONTROL = "version_control"
    CUSTOM = "custom"


@dataclass
class ToolResult:
    """工具结果"""

    success: bool
    content: Any
    error: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)


class BaseTool:
    """基础工具类"""

    def __init__(self, name: str, category: ToolCategory):
        self.name = name
        self.category = category

    async def execute(self, **kwargs) -> ToolResult:
        """执行工具"""
        raise NotImplementedError


class MCPBridge:
    """MCP 协议桥接类"""

    def __init__(self, session_manager, event_bus):
        self.session_manager = session_manager
        self.event_bus = event_bus
        self._tools: Dict[str, BaseTool] = {}
        self._running = False

    def register_tool(self, tool: BaseTool):
        """注册工具"""
        self._tools[tool.name] = tool

    async def start(self):
        """启动 MCP Bridge"""
        self._running = True
        print("✅ MCP Bridge 已启动")
        print(f"📦 已注册工具: {list(self._tools.keys())}")

    async def stop(self):
        """停止 MCP Bridge"""
        self._running = False
        print("🛑 MCP Bridge 已停止")

    async def handle_tool_call(self, tool_name: str, arguments: Dict) -> ToolResult:
        """处理工具调用"""
        tool = self._tools.get(tool_name)
        if not tool:
            return ToolResult(success=False, content=None, error=f"Unknown tool: {tool_name}")

        try:
            result = await tool.execute(**arguments)
            return result
        except Exception as e:
            return ToolResult(success=False, content=None, error=str(e))

    async def list_tools(self) -> Dict[str, Any]:
        """列出所有工具"""
        return {
            "tools": [
                {"name": name, "category": tool.category.value}
                for name, tool in self._tools.items()
            ]
        }
