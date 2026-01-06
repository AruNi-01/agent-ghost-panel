# 技术架构文档

## 1. 系统概述

Agent Ghost Panel 是一个基于 Tmux 的通用 AI Agent 终端多路复用与交互增强框架。

### 1.1 核心目标

- **视图解耦**：将 Agent 推理过程与命令执行结果展示分离
- **交互接管**：支持处理交互式命令（ssh、sudo 等）
- **通用兼容**：支持多种 AI Agent（OpenCode、Claude Code、Codex CLI）
- **可扩展性**：支持插件化扩展

### 1.2 技术选型

| 组件 | 技术选型 | 理由 |
|-----|---------|------|
| 核心语言 | Python 3.10+ | 与 libtmux 完美契合，AI Agent 生态丰富 |
| Tmux 绑定 | libtmux | 官方 Python 绑定，功能完整 |
| 异步框架 | asyncio | Python 原生异步支持 |
| Web 框架 | websockets | 轻量级 WebSocket 实现 |
| 配置格式 | YAML/TOML | 易于编辑和扩展 |

## 2. 架构设计

### 2.1 整体架构

```
┌─────────────────────────────────────────────────────────────┐
│                      Agent Ghost Panel                       │
├─────────────────────────────────────────────────────────────┤
│  ┌─────────────────┐    ┌─────────────────┐    ┌──────────┐│
│  │   Agent Layer   │    │   Control Layer │    │  Tmux    ││
│  │                 │    │                 │    │          ││
│  │ • OpenCode      │◄──►│ • Ghost Daemon  │◄──►│ • Session││
│  │ • Claude Code   │    │ • API Server    │    │ • Window ││
│  │ • Codex CLI     │    │ • Session Mgr   │    │ • Pane   ││
│  │ • Custom Agent  │    │ • Event Bus     │    │          ││
│  └─────────────────┘    └─────────────────┘    └──────────┘│
└─────────────────────────────────────────────────────────────┘
```

### 2.2 组件说明

#### 2.2.1 Agent Layer（Agent 层）

负责与各种 AI Agent 集成：

- **OpenCode 集成**：自定义工具（Custom Tool）
- **Claude Code 集成**：MCP Server
- **Codex CLI 集成**：Shell 包装器

#### 2.2.2 Control Layer（控制层）

Ghost Panel 的核心组件：

- **Ghost Daemon**：守护进程，管理整个系统生命周期
- **API Server**：WebSocket API 服务器
- **Session Manager**：会话管理器
- **Event Bus**：事件总线

#### 2.2.3 Tmux Layer（Tmux 层）

直接与 Tmux 交互：

- **Session Manager**：会话管理
- **Window Manager**：窗口管理
- **Pane Controller**：面板控制
- **Control Mode**：实时事件监听

## 3. 核心模块

### 3.1 Ghost Daemon

```python
class GhostDaemon:
    def __init__(self, config: Config):
        self.config = config
        self.event_bus = EventBus()
        self.session_manager = SessionManager()
        self.api_gateway = APIGateway()
        self.mcp_bridge = MCPBridge()
```

**职责**：
- 初始化所有组件
- 管理系统生命周期
- 处理信号（SIGINT、SIGTERM）

### 3.2 Session Manager

```python
class SessionManager:
    async def create_session(
        self,
        agent_type: str,
        session_name: str = None,
        layout: str = "main-vertical"
    ) -> AgentSession:
        """创建 Agent 会话"""
        
    async def create_side_pane(
        self,
        session: AgentSession,
        pane_type: PaneType,
        command: str = None,
        title: str = None
    ) -> Pane:
        """创建侧边面板"""
```

**会话结构**：
```
Session ($1)
├── Window (@1)
│   ├── Pane (%1) - 主面板 (main)
│   ├── Pane (%2) - Diff 面板 (diff)
│   ├── Pane (%3) - Logs 面板 (logs)
│   └── Pane (%4) - 监控面板 (monitor)
```

### 3.3 Panel Types

| 类型 | 用途 | 特点 |
|-----|------|------|
| MAIN | Agent 主运行面板 | 标准 Shell |
| DIFF | Git Diff 显示 | 保留颜色高亮 |
| LOGS | 日志监控 | 实时 tail -f |
| MONITOR | 系统监控 | htop/btop |
| INTERACTIVE | 交互式命令 | 支持用户输入 |

### 3.4 API Gateway

WebSocket API 服务器，处理以下操作：

- **execute**：在指定面板执行命令
- **capture**：捕获面板输出
- **split**：分割面板
- **switch**：切换面板焦点
- **create_session**：创建会话
- **destroy_session**：销毁会话

### 3.5 Event Bus

事件驱动的通信机制：

```python
class EventType(Enum):
    SESSION_CREATED = "session_created"
    SESSION_DESTROYED = "session_destroyed"
    PANE_CREATED = "pane_created"
    PANE_OUTPUT = "pane_output"
    COMMAND_STARTED = "command_started"
    COMMAND_COMPLETED = "command_completed"
```

## 4. 通信协议

### 4.1 WebSocket API

消息格式（JSON）：

```json
{
  "action": "execute",
  "session_id": "$1",
  "pane_id": "%1",
  "command": "git status",
  "options": {
    "timeout": 30,
    "clean_ansi": true
  }
}
```

响应格式：

```json
{
  "success": true,
  "output": "On branch main\n...",
  "error": null
}
```

### 4.2 MCP Protocol

支持 Model Context Protocol：

```json
{
  "tools": [
    {
      "name": "ghost_execute",
      "description": "Execute command in tmux pane",
      "inputSchema": {
        "type": "object",
        "properties": {
          "command": {"type": "string"},
          "pane_id": {"type": "string"}
        }
      }
    }
  ]
}
```

## 5. ANSI 处理

### 5.1 颜色代码提取

```python
class ANSICleaner:
    def extract_colors(self, text: str) -> List[Tuple[str, ColorStyle]]:
        """提取颜色信息"""
```

### 5.2 颜色映射

| ANSI 代码 | 颜色 | 用途 |
|---------|------|------|
| 31 | 红色 | 删除/错误 |
| 32 | 绿色 | 新增/成功 |
| 33 | 黄色 | 警告 |
| 34 | 蓝色 | 信息 |
| 90-97 | 亮色 | 高亮 |

## 6. 安全性

### 6.1 风险控制

- **权限隔离**：限制 Agent 可操作的会话范围
- **命令白名单**：可配置禁止执行的命令
- **超时控制**：防止命令无限期运行

### 6.2 资源管理

- **会话自动清理**：超时未使用的会话自动销毁
- **内存限制**：防止内存泄漏
- **进程监控**：监控子进程状态

## 7. 性能优化

### 7.1 异步设计

- 全程使用 asyncio
- WebSocket 并发处理
- 非阻塞命令执行

### 7.2 缓存策略

- 会话信息缓存
- 面板输出缓存
- 配置缓存

## 8. 扩展性

### 8.1 插件系统

支持自定义面板类型和命令处理：

```python
class PanePlugin:
    name: str
    pane_type: PaneType
    commands: List[str]
    
    async def execute(self, command: str) -> str:
        ...
```

### 8.2 自定义工具

支持添加自定义 MCP 工具：

```python
class CustomTool(BaseTool):
    async def execute(self, **kwargs) -> ToolResult:
        ...
```

## 9. 部署架构

### 9.1 本地部署

```
┌─────────────────────────────────────────┐
│            本地开发环境                   │
│                                         │
│  ┌─────────────────────────────────┐   │
│  │        Ghost Daemon             │   │
│  │  ┌─────────┐ ┌─────────┐       │   │
│  │  │ API     │ │ Session │       │   │
│  │  │ Server  │ │ Manager │       │   │
│  │  └─────────┘ └─────────┘       │   │
│  └─────────────────────────────────┘   │
│              │                          │
│              ▼                          │
│  ┌─────────────────────────────────┐   │
│  │        Tmux Server              │   │
│  └─────────────────────────────────┘   │
└─────────────────────────────────────────┘
```

## 10. 监控与日志

### 10.1 日志级别

- **DEBUG**：详细调试信息
- **INFO**：常规操作信息
- **WARNING**：警告信息
- **ERROR**：错误信息
- **CRITICAL**：严重错误

### 10.2 日志输出

- 控制台输出
- 文件日志（按日期分割）
- 结构化日志（JSON 格式）

## 11. 故障排查

### 11.1 常见问题

1. **Tmux 未安装**
   ```
   Error: tmux not found
   Solution: apt install tmux / brew install tmux
   ```

2. **端口被占用**
   ```
   Error: Port 8765 already in use
   Solution: ghost start --api-port 8766
   ```

3. **权限问题**
   ```
   Error: Cannot connect to tmux
   Solution: Check tmux socket permissions
   ```

### 11.2 诊断命令

```bash
# 检查 tmux 状态
tmux ls

# 检查 Ghost 状态
ghost status

# 查看日志
tail -f ~/.local/log/ghost/ghost.log
```
