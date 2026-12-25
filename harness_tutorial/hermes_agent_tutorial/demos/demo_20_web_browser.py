#!/usr/bin/env python3
"""demo_20_web_browser.py —— 第 20 章：文件、代码执行、Web 与浏览器工具的边界与编排。

对应章节：第 20 章（文件、搜索、Web、浏览器与代码执行）。
真实源码：tools/browser_cdp_tool.py、tools/browser_supervisor.py、tools/code_execution_tool.py、
tools/builtin/files/。
mini_hermes 模块：execution.py（终端/执行后端编排层）；本案例在 demo 内用确定性替身刻画文件、
代码执行与浏览器三类工具的输入输出契约与安全边界。
"""
from __future__ import annotations

from pathlib import Path

from _support import dumps, fresh_dir, kv, section

from mini_hermes.execution import FakeContainerBackend, TerminalTool

work = fresh_dir("demo_20_web_browser")

# ── ① 文件工具（对应 tools/builtin/files/）─────────────────────────────────
class FileTool:
    """最小文件读写工具：只允许在给定根目录内操作，越界路径拒绝。"""

    def __init__(self, root: Path):
        self.root = root

    def _resolve(self, rel: str) -> Path:
        target = (self.root / rel).resolve()
        if not str(target).startswith(str(self.root.resolve())):
            raise PermissionError("路径越界")
        return target

    def list_dir(self) -> list[str]:
        return sorted(p.name for p in self.root.iterdir() if p.is_file())

    def read(self, rel: str) -> dict:
        try:
            text = self._resolve(rel).read_text(encoding="utf-8")
            return {"ok": True, "name": rel, "chars": len(text), "content": text.strip()}
        except FileNotFoundError:
            return {"ok": False, "name": rel, "error": "文件不存在"}
        except PermissionError as exc:
            return {"ok": False, "name": rel, "error": str(exc)}


(work / "bom.csv").write_text("方案,单价(元/米)\nA,12.5\nB,11.8\n", encoding="utf-8")
files = FileTool(work)

section("1. 文件工具：列目录、读文件、越界与缺失处理")
kv("list_dir", files.list_dir())
kv("read bom.csv", dumps(files.read("bom.csv")))
kv("read 缺失", dumps(files.read("no_such.csv")))
kv("越界读取", dumps(files.read("../secret.csv")))

# ── ② 代码执行工具（对应 tools/code_execution_tool.py）──────────────────────
class CodeExecutionTool:
    """在隔离后端里执行一段代码；mini 版用容器替身的 echo 刻画 stdout/exit 契约。"""

    def __init__(self, backend: FakeContainerBackend):
        self.backend = backend

    def run(self, code: str) -> dict:
        res = self.backend.run(f"echo {code}")
        return {"exit": res.exit_code, "stdout": res.stdout.strip(), "stderr": res.stderr}


section("2. 代码执行工具：stdout / exit / stderr 契约")
code_tool = CodeExecutionTool(FakeContainerBackend())
kv("run 代码", dumps(code_tool.run("print('BOM 差价 0.7 元/米')")))

# 编排层：与终端工具共用同一套后端选择与截断
tool = TerminalTool(backends={"docker": FakeContainerBackend()}, max_output_chars=80)
tr = tool.run("echo 成本明细 " * 20, env_type="docker")
kv("编排层截断", tr.truncated)
kv("编排层 exit", tr.exit_code)

# ── ③ 浏览器工具（对应 tools/browser_cdp_tool.py / browser_supervisor.py）────
PAGES = {
    "https://example.com/bom": {
        "title": "线束 BOM 成本对比",
        "text": "方案 A 12.5 元/米，方案 B 11.8 元/米",
        "links": ["https://example.com/bom/quote", "https://example.com/bom/spec"],
    },
    "https://example.com/bom/quote": {"title": "供应商报价", "text": "三家备选报价已汇总", "links": []},
}


class BrowserSupervisor:
    """浏览器 supervisor：只放行 http/https，本地文件与非标协议一律拦截。"""

    @staticmethod
    def is_allowed(url: str) -> bool:
        return url.startswith(("https://", "http://"))


class MiniBrowser:
    """CDP 页面快照的确定性替身：open → 快照（标题 / 正文 / 链接）。"""

    def __init__(self) -> None:
        self.current: str | None = None
        self.history: list[str] = []

    def open(self, url: str) -> dict:
        if not BrowserSupervisor.is_allowed(url):
            return {"ok": False, "blocked": True, "url": url, "reason": "supervisor 拦截：仅允许 http/https"}
        page = PAGES.get(url)
        if page is None:
            return {"ok": False, "blocked": False, "url": url, "reason": "页面不存在"}
        self.current = url
        self.history.append(url)
        return {"ok": True, "url": url, "title": page["title"], "text": page["text"], "links": page["links"]}


section("3. 浏览器工具：打开页面 → 快照标题/正文/链接 → 跟随链接")
browser = MiniBrowser()
home = browser.open("https://example.com/bom")
kv("open 首页", dumps(home))
child = browser.open(home["links"][0])
kv("跟随链接", dumps(child))
kv("访问历史", browser.history)

section("4. supervisor 边界：非标协议与缺失页面")
kv("拦截 file://", dumps(browser.open("file:///etc/passwd")))
kv("缺失页面", dumps(browser.open("https://example.com/missing")))

section("结论")
kv("一句话", "文件工具限目录内读写，代码执行在隔离后端返回 stdout/exit/stderr，浏览器经 supervisor 只放行 http/https 并产出页面快照；三类工具都挂在统一执行编排层之后，危险命令另走审批钩子")
