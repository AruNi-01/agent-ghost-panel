/**
 * Agent Ghost Panel Plugin for OpenCode
 */

import { tool } from "@opencode-ai/plugin";

const z = tool.schema;

export default async function(input) {
    return {
        tool: {
            "agp-status": tool({
                description: "Check AGP daemon status",
                args: {},
                execute: async (args, ctx) => {
                    return "AGP plugin is loaded successfully!";
                }
            })
        }
    };
}
        });

        proc.on("error", (error) => {
            reject(error);
        });
    });
}

// 定义 AGP 工具
export const agpDiff = tool({
    description: "在 tmux 新窗口显示 git diff（带语法高亮）",
    args: {
        file: z.string().optional().describe("文件路径（可选，默认当前目录）")
    },
    execute: async (args, context) => {
        try {
            const fileArg = args.file ? ` --file ${args.file}` : "";
            const result = await executeAgp(["diff" + fileArg]);
            return `✅ ${result}`;
        } catch (error) {
            return `❌ 执行失败: ${error}`;
        }
    }
});

export const agpLogs = tool({
    description: "实时监控日志文件",
    args: {
        file: z.string().describe("日志文件路径")
    },
    execute: async (args, context) => {
        try {
            const result = await executeAgp(["logs", args.file]);
            return `✅ ${result}`;
        } catch (error) {
            return `❌ 执行失败: ${error}`;
        }
    }
});

export const agpInteractive = tool({
    description: "打开交互式终端（用于 ssh、sudo 等需要用户输入的命令）",
    args: {
        command: z.string().optional().describe("初始命令（可选）")
    },
    execute: async (args, context) => {
        try {
            const cmdArg = args.command ? ` ${args.command}` : "";
            const result = await executeAgp(["interactive" + cmdArg]);
            return `✅ ${result}`;
        } catch (error) {
            return `❌ 执行失败: ${error}`;
        }
    }
});

export const agpStatus = tool({
    description: "查看 AGP 守护进程状态",
    args: {},
    execute: async (args, context) => {
        try {
            const result = await executeAgp(["status"]);
            return result;
        } catch (error) {
            return `❌ AGP 未运行。请先运行: agp start`;
        }
    }
});

export const agpSessions = tool({
    description: "列出所有 tmux 会话",
    args: {},
    execute: async (args, context) => {
        try {
            const result = await executeAgp(["sessions"]);
            return result;
        } catch (error) {
            return `❌ 执行失败: ${error}`;
        }
    }
});

export const agpStart = tool({
    description: "启动 AGP 守护进程",
    args: {},
    execute: async (args, context) => {
        try {
            const result = await executeAgp(["start"]);
            return result;
        } catch (error) {
            return `❌ 启动失败: ${error}`;
        }
    }
});

export const agpStop = tool({
    description: "停止 AGP 守护进程",
    args: {},
    execute: async (args, context) => {
        try {
            const result = await executeAgp(["stop"]);
            return result;
        } catch (error) {
            return `❌ 停止失败: ${error}`;
        }
    }
});

// OpenCode 插件入口 - 必须是 async function
export default async function(input) {
    return {
        tool: {
            "agp-diff": agpDiff,
            "agp-logs": agpLogs,
            "agp-interactive": agpInteractive,
            "agp-status": agpStatus,
            "agp-sessions": agpSessions,
            "agp-start": agpStart,
            "agp-stop": agpStop
        }
    };
}
