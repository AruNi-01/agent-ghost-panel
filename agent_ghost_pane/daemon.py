"""守护进程入口"""

import asyncio
from .core.daemon import GhostDaemon


def main():
    """守护进程主入口"""
    daemon = GhostDaemon()
    try:
        asyncio.run(daemon.start())
    except KeyboardInterrupt:
        print("\n👋 收到中断信号，正在停止...")
        daemon.stop()


if __name__ == "__main__":
    main()
