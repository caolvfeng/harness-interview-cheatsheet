"""Memory：加载 AGENTS.md，剥离 HTML 注释后注入系统提示。"""

from __future__ import annotations

import re
from typing import Any

from .backend import Backend, normalize_path
from .middleware import AgentState, Middleware, ModelRequest

HTML_COMMENT = re.compile(r"<!--.*?-->", re.S)


def strip_html_comments(text: str) -> str:
    return HTML_COMMENT.sub("", text).strip()


class MemoryMiddleware(Middleware):
    name = "MemoryMiddleware"

    def __init__(self, backend: Backend, sources: list[str], add_cache_control: bool = True) -> None:
        self.backend = backend
        self.sources = sources
        self.add_cache_control = add_cache_control

    def before_agent(self, state: AgentState) -> dict[str, Any] | None:
        contents: dict[str, str] = {}
        for source in self.sources:
            try:
                contents[normalize_path(source)] = strip_html_comments(self.backend.read(source))
            except FileNotFoundError:
                continue
        state.memory_contents = contents
        state.trace.append({"event": "memory_loaded", "sources": sorted(contents)})
        return None

    def modify_request(self, state: AgentState, request: ModelRequest) -> ModelRequest:
        if not state.memory_contents:
            return request
        if "<agent_memory>" in request.system_prompt:
            return request
        blocks = ["<agent_memory>"]
        for path, content in state.memory_contents.items():
            blocks.append(f"<file path=\"{path}\">\n{content}\n</file>")
        blocks.append("</agent_memory>")
        request.system_prompt = (request.system_prompt + "\n\n" + "\n".join(blocks)).strip()
        return request