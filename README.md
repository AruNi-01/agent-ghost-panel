# Agent Ghost Panel (AGP)

> 终端 Agent 的隐形之手

**Agent Ghost Panel (AGP)** 是一个基于 Tmux 的通用 AI Agent 终端多路复用与交互增强框架。

## ✨ 特性

- 🌙 **幽灵模式**：Agent 在后台静默运行，不阻塞用户交互
- 📡 **多路复用**：动态创建和管理侧边面板
- 🔄 **交互处理**：完美支持 ssh、sudo 等交互式命令
- 🚀 **无缝集成**：一键启动 OpenCode + AGP + Tmux
- 🎨 **语法高亮**：集成 lumen 实现 git diff 语法高亮
- 🔌 **OpenCode 插件**：直接在 OpenCode 中使用 `/diff` 等命令

## 🚀 快速开始

### 1. 安装

```bash
# 克隆项目
git clone https://github.com/AruNi-01/agent-ghost-pane.git
cd agent-ghost-pane

# 安装依赖
pip install -e .

# 安装 lumen（用于 diff 高亮）
pip install lumen
```

### 2. 一键启动 OpenCode + AGP

```bash
# 启动 OpenCode + AGP（自动管理 tmux）
agp opencode

# 这将：
# 1. 启动 AGP 守护进程
# 2. 创建 tmux 会话 (agp-opencode)
# 3. 启动 OpenCode
# 4. 自动加载 AGP 插件
```

### 3. 在 OpenCode 中使用命令

启动后，直接在 OpenCode 对话中使用：

```
/diff              # 在 tmux 新窗口显示 git diff（带高亮）
/diff src/main.py  # 显示指定文件的 diff
/logs app.log      # 监控日志文件
/interactive       # 打开交互式终端
/status            # 查看 AGP 状态
```

## 📖 命令详解

### AGP CLI 命令

| 命令 | 说明 |
|------|------|
| `agp start` | 启动 AGP 守护进程 |
| `agp stop` | 停止 AGP 守护进程 |
| `agp status` | 查看 AGP 状态 |
| `agp opencode` | 启动 OpenCode + AGP（自动管理 tmux） |
| `agp diff` | 在 tmux 新窗口显示 git diff |
| `agp install opencode` | 安装 OpenCode 插件 |
| `agp sessions` | 列出所有会话 |
| `agp version` | 显示版本 |

### OpenCode 插件命令

| 命令 | 别名 | 功能 |
|------|------|------|
| `/diff [file]` | `/d` | tmux 新窗口显示 git diff（lumen 高亮） |
| `/logs <file>` | `/l` | 实时监控日志文件 |
| `/interactive` | `/i` | 打开交互式终端（ssh/sudo 等） |
| `/status` | `/s` | 查看 AGP 状态 |
| `/sessions` | `/ss` | 列出 tmux 会话 |

### tmux 操作快捷键

在 tmux 窗口中：

```
Ctrl+b, n    # 下一个窗口
Ctrl+b, p    # 上一个窗口
Ctrl+b, d    # 分离会话
Ctrl+b, 0    # 切换到 OpenCode 窗口
Ctrl+b, 1    # 切换到 diff 窗口
```

## 🖥️ tmux 集成

### 自动管理

`agp opencode` 命令会自动管理 tmux：

```bash
# 使用默认会话名
agp opencode

# 指定会话名
agp opencode --session my-session

# 不使用 tmux
agp opencode --no-tmux
```

### 手动管理

```bash
# 查看 tmux 会话
tmux ls

# 附加到会话
tmux attach -t agp-opencode

# 关闭会话
tmux kill-session -t agp-opencode
```

## 🎨 lumen 集成

AGP 集成 lumen 实现带语法高亮的 git diff：

```bash
# 安装 lumen
pip install lumen

# 测试
lumen diff

# 查看帮助
lumen --help
```

## 📂 项目结构

```
agent-ghost-pane/
├── agent_ghost_pane/       # 主包
│   ├── cli.py              # CLI 命令入口
│   ├── core/               # 核心模块
│   │   ├── daemon.py       # 守护进程
│   │   ├── config.py       # 配置
│   │   └── event_bus.py    # 事件总线
│   ├── tmux/               # Tmux 交互
│   ├── api/                # API 网关
│   └── utils/              # 工具函数
├── plugins/                # 插件
│   └── opencode/           # OpenCode 插件
│       ├── __init__.py     # 插件实现
│       └── plugin.json     # 插件配置
├── pyproject.toml          # 项目配置
└── README.md               # 本文档
```

## 🔧 配置

### 默认配置

- **API 端口**: 8765
- **Tmux 会话**: agp-opencode
- **Tmux 窗口**: opencode, diff, logs, interactive

### 自定义配置

通过命令行参数：

```bash
agp start --api-port 9000
agp opencode --session my-session --api-port 9000
agp diff --session my-session
```

## 🏗️ 架构设计

```
┌─────────────────────────────────────────────────────────────────┐
│                        Agent Ghost Panel                         │
├─────────────────────────────────────────────────────────────────┤
│                                                                  │
│  ┌─────────────────────┐    ┌─────────────────────────────┐    │
│  │     OpenCode        │    │       AGP 守护进程           │    │
│  │                     │    │                             │    │
│  │  ┌───────────────┐  │    │  ┌───────────────────────┐  │    │
│  │  │ AGP 插件      │  │◄──►│  │    WebSocket API      │  │    │
│  │  │ • /diff       │  │    │  │    ws://127.0.0.1:8765 │  │    │
│  │  │ • /logs       │  │    │  └───────────────────────┘  │    │
│  │  │ • /interactive│  │    │            │                │    │
│  │  └───────────────┘  │    │            ▼                │    │
│  └─────────────────────┘    │  ┌───────────────────────┐  │    │
│                             │  │   Tmux Session Mgr   │  │    │
│                             │  │   agp-opencode       │  │    │
│                             │  └───────────────────────┘  │    │
│                             └─────────────────────────────┘    │
│                                                                  │
│  ┌─────────────────────────────────────────────────────────┐  │
│  │                     Tmux 会话                            │  │
│  │                                                          │  │
│  │  [opencode]  ← OpenCode 主窗口                          │  │
│  │     │                                                 │  │
│  │     ├── [diff]     ← lumen git diff（语法高亮）        │  │
│  │     ├── [logs]     ← tail -f 日志监控                  │  │
│  │     └── [interactive] ← 交互式终端（ssh/sudo）         │  │
│  │                                                          │  │
│  └─────────────────────────────────────────────────────────┘  │
│                                                                  │
└─────────────────────────────────────────────────────────────────┘
```

## 📦 安装 AGP 插件到 OpenCode

```bash
# 安装插件到 ~/.opencode/plugins/
agp install opencode

# 安装 lumen（diff 高亮需要）
pip install lumen

# 重启 OpenCode，插件自动加载
```

## 🔨 开发

### 运行测试

```bash
pytest tests/
```

### 代码风格

```bash
# 格式化代码
black src/

# 检查代码
ruff check src/
```

### 添加新命令

1. 在 `plugins/opencode/__init__.py` 中添加命令实现
2. 在 `plugin.json` 中注册命令
3. 在 `cli.py` 中添加对应命令

## 📄 许可证

MIT License - 详见 [LICENSE](LICENSE) 文件

## 🤝 贡献

欢迎贡献代码！请提交 Pull Request 或 Issue。

## 📞 联系方式

- 项目主页：https://github.com/AruNi-01/agent-ghost-pane
- 问题反馈：https://github.com/AruNi-01/agent-ghost-pane/issues
