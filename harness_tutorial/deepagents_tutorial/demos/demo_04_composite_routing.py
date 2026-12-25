"""demo 04：CompositeBackend 按路径前缀把请求路由到不同后端。"""

from __future__ import annotations

import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from deepagents.backends import CompositeBackend, FilesystemBackend


def main() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        workspace = root / "workspace"
        memories = root / "memories"
        workspace.mkdir()
        memories.mkdir()
        backend = CompositeBackend(
            default=FilesystemBackend(root_dir=workspace, virtual_mode=True),
            routes={"/memories/": FilesystemBackend(root_dir=memories, virtual_mode=True)},
        )
        backend.write("/work.txt", "工作区文件\n")
        backend.write("/memories/pref.md", "偏好：使用中文回答\n")
        print("workspace 实际文件：", sorted(p.relative_to(workspace).as_posix() for p in workspace.rglob("*") if p.is_file()))
        print("memories 实际文件：", sorted(p.relative_to(memories).as_posix() for p in memories.rglob("*") if p.is_file()))
        print("读取 /work.txt:", repr(backend.read("/work.txt").file_data["content"]))
        print("读取 /memories/pref.md:", repr(backend.read("/memories/pref.md").file_data["content"]))


if __name__ == "__main__":
    main()