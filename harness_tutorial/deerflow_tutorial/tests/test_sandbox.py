"""虚拟沙箱：路径映射、内存文件系统、受限 shell 与租约池。"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from mini_deerflow.sandbox import (  # noqa: E402
    LocalVirtualSandboxProvider,
    SandboxCapacityError,
    SandboxPathError,
    ShellSecurityError,
    VirtualSandbox,
    VirtualShell,
    VirtualPathMapper,
)


class TestPathMapper(unittest.TestCase):
    def test_relative_and_absolute_mounts(self):
        mapper = VirtualPathMapper("t1")
        self.assertEqual(mapper.canonical("notes/a.md"), "/mnt/user-data/workspace/notes/a.md")
        self.assertEqual(
            mapper.canonical("/mnt/user-data/outputs/r.md"),
            "/mnt/user-data/outputs/r.md",
        )

    def test_path_traversal_rejected(self):
        mapper = VirtualPathMapper("t1")
        with self.assertRaises(SandboxPathError):
            mapper.canonical("/mnt/user-data/workspace/../../etc/passwd")
        with self.assertRaises(SandboxPathError):
            mapper.canonical("../../etc/passwd")

    def test_to_physical_mapping(self):
        mapper = VirtualPathMapper("t1", physical_base="/data/threads/t1/user-data")
        self.assertEqual(
            mapper.to_physical("/mnt/user-data/workspace/a.md"),
            "/data/threads/t1/user-data/workspace/a.md",
        )
        self.assertEqual(mapper.to_physical("/mnt/skills/research/SKILL.md"), "skills/research/SKILL.md")


class TestVirtualSandbox(unittest.TestCase):
    def setUp(self):
        self.sb = VirtualSandbox("t1")

    def test_write_read_list_dir_roundtrip(self):
        self.sb.write_file("work/hello.txt", "hello")
        self.assertEqual(self.sb.read_file("work/hello.txt"), "hello")
        entries = self.sb.list_dir("/mnt/user-data/workspace")
        self.assertIn("work", [e["name"] for e in entries])

    def test_str_replace_expected_count_and_delete(self):
        self.sb.write_file("a.txt", "foo foo bar")
        msg = self.sb.str_replace("a.txt", "foo", "baz", expected_count=2)
        self.assertIn("replaced 2", msg)
        self.assertEqual(self.sb.read_file("a.txt"), "baz baz bar")
        with self.assertRaises(ValueError):
            self.sb.str_replace("a.txt", "foo", "x", expected_count=5)
        self.sb.delete("a.txt")
        with self.assertRaises(FileNotFoundError):
            self.sb.read_file("a.txt")

    def test_mkdir_parents_and_skills_provision(self):
        with self.assertRaises(SandboxPathError):
            self.sb.mkdir("/mnt/user-data/workspace/deep/nested", parents=False)
        self.sb.mkdir("/mnt/user-data/workspace/deep", parents=True)
        self.sb.mkdir("/mnt/user-data/workspace/deep/nested", parents=False)
        with self.assertRaises(SandboxPathError):
            self.sb.write_file("/mnt/skills/x/SKILL.md", "body")
        self.sb.write_file("/mnt/skills/x/SKILL.md", "body", provision=True)
        self.assertEqual(self.sb.read_file("/mnt/skills/x/SKILL.md"), "body")


class TestVirtualShell(unittest.TestCase):
    def setUp(self):
        self.sb = VirtualSandbox("t1")
        self.shell = VirtualShell(self.sb)

    def test_echo_redirect_cat_ls_grep_wc(self):
        r = self.shell.execute("echo hello-deerflow > note.txt")
        self.assertEqual(r.exit_code, 0, r.stderr)
        self.assertEqual(self.shell.execute("cat note.txt").stdout.strip(), "hello-deerflow")
        self.sb.write_file("log.txt", "alpha line\nbeta line\n")
        self.assertIn("log.txt", self.shell.execute("ls").stdout)
        grep = self.shell.execute("grep alpha log.txt")
        self.assertEqual(grep.exit_code, 0)
        self.assertIn("alpha", grep.stdout)
        wc = self.shell.execute("wc -c log.txt")
        self.assertIn(str(len("alpha line\nbeta line\n".encode("utf-8"))), wc.stdout)

    def test_and_chaining_cd_pwd_and_unknown_command(self):
        r = self.shell.execute("mkdir sub && cd sub && pwd")
        self.assertEqual(r.exit_code, 0, r.stderr)
        self.assertEqual(r.stdout.strip(), "/mnt/user-data/workspace/sub")
        missing = self.shell.execute("definitely-not-a-cmd")
        self.assertEqual(missing.exit_code, 127)
        self.assertIn("command not found", missing.stderr)

    def test_forbidden_meta_and_traversal(self):
        with self.assertRaises(ShellSecurityError):
            self.shell.execute("echo a; echo b")
        with self.assertRaises(ShellSecurityError):
            self.shell.execute("echo a | grep a")
        traversal = self.shell.execute("cat ../../etc/passwd")
        self.assertNotEqual(traversal.exit_code, 0)
        self.assertEqual(traversal.stdout, "")


class TestSandboxProvider(unittest.TestCase):
    def test_acquire_reuse_refcount_and_release(self):
        provider = LocalVirtualSandboxProvider(max_active=4)
        lease1 = provider.acquire("t-a")
        lease2 = provider.acquire("t-a")
        self.assertIs(lease1, lease2)
        self.assertEqual(lease1.refcount, 2)
        self.assertTrue(provider.active_lease("t-a") is not None)
        provider.release("t-a")
        self.assertEqual(provider.active_lease("t-a").refcount, 1)
        provider.release("t-a")
        self.assertIsNone(provider.get("t-a"))
        self.assertIsNone(provider.active_lease("t-a"))

    def test_capacity_error_and_active_lease(self):
        provider = LocalVirtualSandboxProvider(max_active=2)
        provider.acquire("t1")
        provider.acquire("t2")
        with self.assertRaises(SandboxCapacityError):
            provider.acquire("t3")

        other = LocalVirtualSandboxProvider()
        lease = other.acquire("t-b")
        active = other.active_lease("t-b")
        self.assertEqual(active.lease_id, lease.lease_id)
        self.assertEqual(active.sandbox.thread_id, "t-b")


if __name__ == "__main__":
    unittest.main()
