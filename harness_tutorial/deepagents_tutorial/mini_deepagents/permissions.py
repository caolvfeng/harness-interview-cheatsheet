"""文件权限：按声明顺序首条命中，默认允许。"""

from __future__ import annotations

import fnmatch
from dataclasses import dataclass
from typing import Literal

from .backend import normalize_path

Decision = Literal["allow", "deny", "interrupt"]


@dataclass
class PermissionRule:
    operations: list[Literal["read", "write"]]
    paths: list[str]
    mode: Decision = "allow"

    def matches(self, operation: str, path: str) -> bool:
        if operation not in self.operations:
            return False
        target = normalize_path(path)
        return any(fnmatch.fnmatch(target, normalize_path(pattern)) for pattern in self.paths)


def evaluate_permission(rules: list[PermissionRule], operation: str, path: str) -> Decision:
    for rule in rules:
        if rule.matches(operation, path):
            return rule.mode
    return "allow"