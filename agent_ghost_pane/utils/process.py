"""进程管理模块"""

import asyncio
import subprocess
from typing import Optional, Dict, Any
from dataclasses import dataclass
from enum import Enum
import signal


class ProcessState(Enum):
    """进程状态枚举"""

    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


@dataclass
class ProcessInfo:
    """进程信息数据类"""

    pid: int
    command: str
    state: ProcessState
    return_code: Optional[int] = None
    stdout: Optional[str] = None
    stderr: Optional[str] = None


class ProcessManager:
    """进程管理器"""

    def __init__(self):
        self._processes: Dict[int, asyncio.subprocess.Process] = {}

    async def execute(
        self,
        command: str,
        shell: bool = True,
        timeout: Optional[int] = None,
        env: Optional[Dict[str, str]] = None,
        cwd: Optional[str] = None,
    ) -> ProcessInfo:
        """执行命令并等待完成"""

        process = await asyncio.create_subprocess_shell(
            command,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            env=env,
            cwd=cwd,
        )

        self._processes[process.pid] = process

        try:
            stdout, stderr = await asyncio.wait_for(process.communicate(), timeout=timeout)

            return ProcessInfo(
                pid=process.pid,
                command=command,
                state=ProcessState.COMPLETED,
                return_code=process.returncode,
                stdout=stdout.decode("utf-8", errors="replace"),
                stderr=stderr.decode("utf-8", errors="replace"),
            )
        except asyncio.TimeoutError:
            process.terminate()
            return ProcessInfo(
                pid=process.pid,
                command=command,
                state=ProcessState.FAILED,
                return_code=-1,
                stdout="",
                stderr="Command timed out",
            )
        finally:
            self._processes.pop(process.pid, None)

    async def execute_streaming(
        self,
        command: str,
        on_output: Optional[callable] = None,
        shell: bool = True,
        timeout: Optional[int] = None,
        env: Optional[Dict[str, str]] = None,
        cwd: Optional[str] = None,
    ) -> ProcessInfo:
        """流式执行命令"""

        process = await asyncio.create_subprocess_shell(
            command,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            env=env,
            cwd=cwd,
        )

        self._processes[process.pid] = process

        stdout_task = asyncio.create_task(self._read_stream(process.stdout, on_output))
        stderr_task = asyncio.create_task(self._read_stream(process.stderr, on_output))

        try:
            await asyncio.wait_for(process.wait(), timeout=timeout)
        except asyncio.TimeoutError:
            process.terminate()
            await process.wait()

        await asyncio.gather(stdout_task, stderr_task, return_exceptions=True)

        self._processes.pop(process.pid, None)

        return ProcessInfo(
            pid=process.pid,
            command=command,
            state=ProcessState.COMPLETED,
            return_code=process.returncode,
        )

    async def _read_stream(self, stream, callback: Optional[callable]):
        """读取流并调用回调"""
        while True:
            line = await stream.readline()
            if not line:
                break
            if callback:
                callback(line.decode("utf-8", errors="replace").rstrip())

    async def kill(self, pid: int, signal_: int = signal.SIGTERM):
        """终止进程"""
        if pid in self._processes:
            process = self._processes[pid]
            process.terminate()
            try:
                await asyncio.wait_for(process.wait(), timeout=5.0)
            except asyncio.TimeoutError:
                process.kill()
            finally:
                self._processes.pop(pid, None)

    async def kill_all(self):
        """终止所有进程"""
        for pid in list(self._processes.keys()):
            await self.kill(pid)

    def is_running(self, pid: int) -> bool:
        """检查进程是否运行"""
        return pid in self._processes
