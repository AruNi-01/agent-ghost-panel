"""配置管理模块"""

from pathlib import Path
from typing import Optional
from dataclasses import dataclass, field
from dotenv import load_dotenv

# 加载环境变量
load_dotenv()


@dataclass
class Config:
    """全局配置类"""

    # Tmux 配置
    tmux_socket_path: str = "/tmp/tmux-ghost/default"
    tmux_socket_name: str = "ghost"

    # API 配置
    api_socket_path: str = "/tmp/ghost-api.sock"
    api_host: str = "127.0.0.1"
    api_port: int = 8765

    # 会话配置
    session_prefix: str = "ghost-"
    default_layout: str = "main-vertical"

    # 路径配置
    config_dir: Path = field(default_factory=lambda: Path.home() / ".config" / "ghost")
    log_dir: Path = field(default_factory=lambda: Path.home() / ".local" / "log" / "ghost")
    data_dir: Path = field(default_factory=lambda: Path.home() / ".local" / "share" / "ghost")

    # 功能开关
    enable_control_mode: bool = True
    enable_ansi_cleaning: bool = True
    enable_auto_layout: bool = True

    # Agent 配置
    agent_configs: dict = field(default_factory=dict)

    @classmethod
    def load(cls, config_path: Optional[Path] = None) -> "Config":
        """从配置文件加载配置"""
        if config_path is None:
            config_path = cls.config_dir / "config.yaml"

        if config_path.exists():
            # TODO: 从 YAML 文件加载配置
            pass

        return cls()

    def ensure_directories(self):
        """确保必要目录存在"""
        for directory in [self.config_dir, self.log_dir, self.data_dir]:
            directory.mkdir(parents=True, exist_ok=True)
