/**
 * Agent Ghost Panel Plugin for OpenCode
 */

import { tool } from "@opencode-ai/plugin";
import WebSocket from "ws";

const z = tool.schema;

/**
 * 与 AGP 守护进程通信
 * @param {Object} data - 请求数据
 * @returns {Promise<Object>} 响应结果
 */
function callAgpDaemon(data) {
    return new Promise((resolve, reject) => {
        const ws = new WebSocket("ws://127.0.0.1:8765");

        const timeout = setTimeout(() => {
            ws.terminate();
            reject(new Error("Connection timeout to AGP daemon (127.0.0.1:8765)"));
        }, 2000);

        ws.on("open", () => {
            ws.send(json.stringify(data));
        });

        ws.on("message", (message) => {
            clearTimeout(timeout);
            ws.close();
            try {
                resolve(JSON.parse(message.toString()));
            } catch (e) {
                reject(e);
            }
        });

        ws.on("error", (error) => {
            clearTimeout(timeout);
            reject(new Error(`Failed to connect to AGP daemon: ${error.message}`));
        });
    });
}

// 兼容性辅助：JSON 在某些环境可能未定义
const json = {
    stringify: (v) => JSON.stringify(v),
    parse: (v) => JSON.parse(v)
};

// OpenCode 插件入口
export const AgentGhostPanel = async (ctx) => {
    // 定义所有 AGP 工具
    const agpDiff = tool({
        description: "在 tmux 新窗口显示 git diff（使用 lumen）",
        args: {
            file: z.string().optional().describe("文件路径或目录（可选）"),
            session: z.string().optional().describe("tmux 会话名称（可选，默认 agp-opencode）")
        },
        execute: async (args) => {
            try {
                const response = await callAgpDaemon({
                    action: "diff",
                    file: args.file,
                    session: args.session || "agp-opencode",
                    window: "diff"
                });
                if (response.error) return `❌ ${response.error}`;
                return `✅ ${response.message || "Diff window created"}`;
            } catch (error) {
                return `❌ 执行失败: ${error.message}`;
            }
        }
    });

    const agpLogs = tool({
        description: "实时监控日志文件",
        args: {
            file: z.string().describe("日志文件路径"),
            session: z.string().optional().describe("tmux 会话名称（可选，默认 agp-opencode）")
        },
        execute: async (args) => {
            try {
                const response = await callAgpDaemon({
                    action: "execute",
                    session_id: args.session || "agp-opencode",
                    pane_id: "log",
                    command: `tail -f ${args.file}`
                });
                if (response.error) return `❌ ${response.error}`;
                return `✅ Started monitoring logs in 'log' pane`;
            } catch (error) {
                return `❌ 执行失败: ${error.message}`;
            }
        }
    });

    const agpInteractive = tool({
        description: "打开交互式终端",
        args: {
            command: z.string().optional().describe("初始命令（可选）"),
            session: z.string().optional().describe("tmux 会话名称（可选，默认 agp-opencode）")
        },
        execute: async (args) => {
            try {
                const response = await callAgpDaemon({
                    action: "execute",
                    session_id: args.session || "agp-opencode",
                    pane_id: "shell",
                    command: args.command || "bash"
                });
                if (response.error) return `❌ ${response.error}`;
                return `✅ Command sent to 'shell' pane`;
            } catch (error) {
                return `❌ 执行失败: ${error.message}`;
            }
        }
    });

    const agpStatus = tool({
        description: "查看 AGP 状态",
        args: {},
        execute: async () => {
            try {
                const response = await callAgpDaemon({ action: "status" });
                if (response.error) return `❌ ${response.error}`;
                return `🟢 AGP Daemon Status: ${response.status}\nSessions: ${response.session_count}`;
            } catch (error) {
                return `❌ AGP 未运行。`;
            }
        }
    });

    const agpSessions = tool({
        description: "列出所有 tmux 会话",
        args: {},
        execute: async () => {
            try {
                const response = await callAgpDaemon({ action: "list_sessions" });
                if (response.error) return `❌ ${response.error}`;
                const list = response.sessions.map(s => `• ${s.session_name}`).join("\n");
                return list || "No active sessions";
            } catch (error) {
                return `❌ 执行失败: ${error.message}`;
            }
        }
    });

    const agpWindBack = tool({
        description: "跳转到上一个 tmux 窗口",
        args: {
            session: z.string().optional().describe("tmux 会话名称（可选，默认当前或 agp-opencode）")
        },
        execute: async (args) => {
            try {
                const response = await callAgpDaemon({
                    action: "wind",
                    direction: "back",
                    session: args.session
                });
                if (response.error) return `❌ ${response.error}`;
                return `✅ ${response.message || "Switched to last window"}`;
            } catch (error) {
                return `❌ 执行失败: ${error.message}`;
            }
        }
    });

    const agpWindForward = tool({
        description: "跳转到下一个 tmux 窗口",
        args: {
            session: z.string().optional().describe("tmux 会话名称（可选，默认当前或 agp-opencode）")
        },
        execute: async (args) => {
            try {
                const response = await callAgpDaemon({
                    action: "wind",
                    direction: "forward",
                    session: args.session
                });
                if (response.error) return `❌ ${response.error}`;
                return `✅ ${response.message || "Switched to next window"}`;
            } catch (error) {
                return `❌ 执行失败: ${error.message}`;
            }
        }
    });

    return {
        tool: {
            "agp-diff": agpDiff,
            "agp-logs": agpLogs,
            "agp-interactive": agpInteractive,
            "agp-status": agpStatus,
            "agp-sessions": agpSessions,
            "agp-wind-back": agpWindBack,
            "agp-wind-forward": agpWindForward
        }
    };
};
