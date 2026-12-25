"""demo 03：直接调用 FilesystemBackend，观察文件 CRUD、glob 与 grep 的返回结构。"""

from __future__ import annotations

import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from deepagents.backends import FilesystemBackend


def main() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        backend = FilesystemBackend(root_dir=tmp, virtual_mode=True)
        print("write:", backend.write("/docs/a.md", "# Alpha\nhello deepagents\n").path)
        print("write:", backend.write("/docs/b.md", "# Beta\nalpha again\n").path)
        read = backend.read("/docs/a.md")
        print("read:", repr(read.file_data["content"]))
        print("ls:", [entry["path"] for entry in backend.ls("/docs").entries or []])
        print("glob:", backend.glob("**/*.md").matches)
        grep = backend.grep("alpha", path="/")
        print("grep:", [(m["path"], m["line"]) for m in (grep.matches or [])])
        print("edit:", backend.edit("/docs/a.md", "hello deepagents", "hello filesystem").error)
        print("after edit contains filesystem:", "hello filesystem" in backend.read("/docs/a.md").file_data["content"])
        print("delete:", backend.delete("/docs/b.md").error)
        print("final ls:", [entry["path"] for entry in backend.ls("/docs").entries or []])


if __name__ == "__main__":
    main()