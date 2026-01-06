"""ANSI 转义字符处理模块"""

import re
from typing import Dict, List, Tuple, Optional
from dataclasses import dataclass
from enum import Enum


class ColorCode(Enum):
    """颜色代码枚举"""

    # 前景色
    BLACK = 30
    RED = 31
    GREEN = 32
    YELLOW = 33
    BLUE = 34
    MAGENTA = 35
    CYAN = 36
    WHITE = 37

    # 亮色
    BRIGHT_BLACK = 90
    BRIGHT_RED = 91
    BRIGHT_GREEN = 92
    BRIGHT_YELLOW = 93
    BRIGHT_BLUE = 94
    BRIGHT_MAGENTA = 95
    BRIGHT_CYAN = 96
    BRIGHT_WHITE = 97

    # 背景色
    BG_BLACK = 40
    BG_RED = 41
    BG_GREEN = 42
    BG_YELLOW = 43
    BG_BLUE = 44
    BG_MAGENTA = 45
    BG_CYAN = 46
    BG_WHITE = 47


@dataclass
class ColorStyle:
    """颜色样式数据类"""

    foreground: Optional[ColorCode] = None
    background: Optional[ColorCode] = None
    bold: bool = False
    dim: bool = False
    italic: bool = False
    underline: bool = False
    blink: bool = False
    reverse: bool = False
    hidden: bool = False


class ANSICleaner:
    """ANSI 转义字符清洗器"""

    # ANSI 转义序列正则
    ANSI_ESCAPE = re.compile(r"\x1B(?:[@-Z\\-_]|\[[0-?]*[ -/]*[@-~])")

    # SGR (Select Graphic Rendition) 参数解析
    SGR_PATTERN = re.compile(r"\x1B\[([\d;]*)m")

    def __init__(self):
        self._color_map: Dict[str, ColorStyle] = {}

    def clean(self, text: str) -> str:
        """清洗 ANSI 转义字符"""
        return self.ANSI_ESCAPE.sub("", text)

    def extract_colors(self, text: str) -> List[Tuple[str, ColorStyle]]:
        """提取颜色信息"""
        results = []
        current_pos = 0

        for match in self.SGR_PATTERN.finditer(text):
            # 添加非颜色文本
            before = text[current_pos : match.start()]
            if before:
                results.append((before, ColorStyle()))

            # 解析颜色参数
            params = match.group(1).split(";") if match.group(1) else ["0"]
            style = self._parse_sgr_params(params)

            # 添加颜色文本
            end_pos = match.end()
            next_match = self.SGR_PATTERN.search(text, end_pos)
            colored_text = text[end_pos : next_match.start() if next_match else None]
            if colored_text:
                results.append((colored_text, style))

            current_pos = end_pos

        # 添加剩余文本
        if current_pos < len(text):
            results.append((text[current_pos:], ColorStyle()))

        return results

    def _parse_sgr_params(self, params: List[str]) -> ColorStyle:
        """解析 SGR 参数"""
        style = ColorStyle()

        i = 0
        while i < len(params):
            param = params[i]

            if param == "0":
                # 重置所有样式
                style = ColorStyle()
            elif param == "1":
                style.bold = True
            elif param == "2":
                style.dim = True
            elif param == "3":
                style.italic = True
            elif param == "4":
                style.underline = True
            elif param == "5":
                style.blink = True
            elif param == "7":
                style.reverse = True
            elif param == "8":
                style.hidden = True
            elif param == "30":
                style.foreground = ColorCode.BLACK
            elif param == "31":
                style.foreground = ColorCode.RED
            elif param == "32":
                style.foreground = ColorCode.GREEN
            elif param == "33":
                style.foreground = ColorCode.YELLOW
            elif param == "34":
                style.foreground = ColorCode.BLUE
            elif param == "35":
                style.foreground = ColorCode.MAGENTA
            elif param == "36":
                style.foreground = ColorCode.CYAN
            elif param == "37":
                style.foreground = ColorCode.WHITE
            elif param == "40":
                style.background = ColorCode.BG_BLACK
            elif param == "41":
                style.background = ColorCode.BG_RED
            elif param == "42":
                style.background = ColorCode.BG_GREEN
            elif param == "43":
                style.background = ColorCode.BG_YELLOW
            elif param == "44":
                style.background = ColorCode.BG_BLUE
            elif param == "45":
                style.background = ColorCode.BG_MAGENTA
            elif param == "46":
                style.background = ColorCode.BG_CYAN
            elif param == "47":
                style.background = ColorCode.BG_WHITE

            i += 1

        return style

    def to_html(self, text: str) -> str:
        """转换为 HTML 格式"""
        colored_parts = self.extract_colors(text)

        html_parts = []
        for content, style in colored_parts:
            content = content.replace("&", "&amp;")
            content = content.replace("<", "&lt;")
            content = content.replace(">", "&gt;")

            if style.foreground or style.background or style.bold:
                classes = []
                styles = []

                if style.foreground:
                    classes.append(f"fg-{style.foreground.value}")
                if style.background:
                    styles.append(f"background-color: {self._color_to_hex(style.background)}")
                if style.bold:
                    classes.append("bold")
                if style.dim:
                    classes.append("dim")
                if style.italic:
                    classes.append("italic")

                class_str = f' class="{" ".join(classes)}"' if classes else ""
                style_str = f' style="{"; ".join(styles)}"' if styles else ""

                html_parts.append(f"<span{class_str}{style_str}>{content}</span>")
            else:
                html_parts.append(content)

        return "".join(html_parts)

    def _color_to_hex(self, color_code: ColorCode) -> str:
        """颜色代码转十六进制"""
        color_map = {
            ColorCode.BLACK: "#000000",
            ColorCode.RED: "#FF0000",
            ColorCode.GREEN: "#00FF00",
            ColorCode.YELLOW: "#FFFF00",
            ColorCode.BLUE: "#0000FF",
            ColorCode.MAGENTA: "#FF00FF",
            ColorCode.CYAN: "#00FFFF",
            ColorCode.WHITE: "#FFFFFF",
            ColorCode.BG_BLACK: "#000000",
            ColorCode.BG_RED: "#FF0000",
            ColorCode.BG_GREEN: "#00FF00",
            ColorCode.BG_YELLOW: "#FFFF00",
            ColorCode.BG_BLUE: "#0000FF",
            ColorCode.BG_MAGENTA: "#FF00FF",
            ColorCode.BG_CYAN: "#00FFFF",
            ColorCode.BG_WHITE: "#FFFFFF",
        }

        return color_map.get(color_code, "#000000")

    def to_markdown(self, text: str) -> str:
        """转换为 Markdown 格式（简化版）"""
        cleaned = self.clean(text)
        return cleaned
