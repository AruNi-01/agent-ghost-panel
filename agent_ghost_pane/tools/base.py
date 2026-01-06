"""基础工具接口"""

from typing import Dict, Any, Optional
from dataclasses import dataclass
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
    metadata: Dict[str, Any] = None


class BaseTool:
    """基础工具类"""

    def __init__(self, name: str, category: ToolCategory):
        self.name = name
        self.category = category

    async def execute(self, **kwargs) -> ToolResult:
        """执行工具"""
        raise NotImplementedError

    def get_schema(self) -> Dict[str, Any]:
        """获取工具模式"""
        return {
            "name": self.name,
            "category": self.category.value,
            "description": self.__doc__ or "",
            "parameters": {},
        }
