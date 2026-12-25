from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from mini_deepagents.middleware import AgentState
from mini_deepagents.types import ModelResponse, ToolCall


class ScriptedModel:
    def __init__(self, responses):
        self.responses = list(responses)
        self.requests = []

    def __call__(self, request):
        self.requests.append(request)
        if not self.responses:
            raise AssertionError("scripted model exhausted")
        item = self.responses.pop(0)
        if isinstance(item, ModelResponse):
            return item
        return ModelResponse(content=str(item))


@pytest.fixture
def agent_state():
    return AgentState()


def tc(call_id, name, args=None):
    return ToolCall(call_id, name, args or {})