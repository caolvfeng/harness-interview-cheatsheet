# -*- coding: utf-8 -*-
"""包级契约：版本号、__all__、模块可导入、零第三方依赖、确定性。"""
from __future__ import annotations

import ast
import sys
import unittest
from pathlib import Path

_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(_ROOT))

import mini_weknora  # noqa: E402

_SUBMODULES = (
    "agent", "catalog", "channels", "chunker", "crypto", "datasource",
    "dialog", "docreader", "embedding", "entities", "errors", "evalmetrics",
    "governance", "index", "rbac", "retrieval", "security", "store",
    "tasks", "wiki",
)

#: 运行环境站点定制（sitecustomize / editable finder）预置进 sys.modules 的非标准库顶层，
#: 与 mini_weknora 自身无关；断言时只把它们视为环境噪声，不计入“第三方依赖”。
_PRELOADED_NOISE = {
    "__editable___danks_engine_0_1_0_finder",
    "__editable___mpl_viz_1_0_0_finder",
    "__main__",
    "_aio_mpl_fontconfig",
    "_distutils_hack",
}


class TestPackageVersion(unittest.TestCase):
    def test_version_is_0_1_0(self) -> None:
        self.assertEqual(mini_weknora.__version__, "0.1.0")


class TestAllExport(unittest.TestCase):
    def test_all_is_list_of_str(self) -> None:
        self.assertIsInstance(mini_weknora.__all__, list)
        self.assertTrue(all(isinstance(n, str) for n in mini_weknora.__all__))

    def test_all_has_no_duplicates(self) -> None:
        self.assertEqual(len(mini_weknora.__all__), len(set(mini_weknora.__all__)))

    def test_every_all_name_is_resolvable(self) -> None:
        for name in mini_weknora.__all__:
            self.assertTrue(hasattr(mini_weknora, name), f"missing export: {name}")
            self.assertIsNotNone(getattr(mini_weknora, name), name)


class TestModulesImportable(unittest.TestCase):
    def test_all_submodules_importable(self) -> None:
        for name in _SUBMODULES:
            mod = __import__(f"mini_weknora.{name}", fromlist=[name])
            self.assertIsNotNone(mod, name)
            self.assertIn(f"mini_weknora.{name}", sys.modules)

    def test_package_module_count(self) -> None:
        mini_mods = [k for k in sys.modules if k == "mini_weknora" or k.startswith("mini_weknora.")]
        self.assertEqual(len(mini_mods), 1 + len(_SUBMODULES))


class TestNoThirdParty(unittest.TestCase):
    def test_source_imports_only_stdlib_or_mini(self) -> None:
        allowed = set(sys.stdlib_module_names) | {"mini_weknora"}
        src_dir = _ROOT / "mini_weknora"
        for py in sorted(src_dir.glob("*.py")):
            tree = ast.parse(py.read_text(encoding="utf-8"), filename=str(py))
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        top = alias.name.split(".")[0]
                        self.assertIn(top, allowed, f"{py.name}: {alias.name}")
                elif isinstance(node, ast.ImportFrom):
                    if node.level == 0:
                        top = (node.module or "").split(".")[0]
                        self.assertIn(top, allowed, f"{py.name}: from {node.module}")

    def test_sys_modules_foreign_only_noise(self) -> None:
        stdlib = set(sys.stdlib_module_names)
        foreign = {
            k.split(".")[0] for k in sys.modules
            if k.split(".")[0] not in stdlib
            and k.split(".")[0] != "mini_weknora"
        }
        self.assertTrue(foreign <= _PRELOADED_NOISE | {"tests"}, foreign - _PRELOADED_NOISE)


class TestDeterminism(unittest.TestCase):
    def test_hash_embedding_same_input_same_vector(self) -> None:
        from mini_weknora import HashEmbedding
        emb = HashEmbedding()
        self.assertEqual(emb.embed("比亚迪海豹价格"), emb.embed("比亚迪海豹价格"))

    def test_two_fresh_stores_same_sequence_ids(self) -> None:
        from mini_weknora import MemoryStore
        a, b = MemoryStore(), MemoryStore()
        ta, tb = a.create_tenant("A"), b.create_tenant("A")
        ua, ub = a.create_user("U"), b.create_user("U")
        kba, kbb = a.create_kb(ta.id, "k", "document"), b.create_kb(tb.id, "k", "document")
        self.assertEqual(ta.id, tb.id)
        self.assertEqual(ua.id, ub.id)
        self.assertEqual(kba.id, kbb.id)

    def test_scripted_model_deterministic_answer(self) -> None:
        from mini_weknora import ScriptedChatModel
        m = ScriptedChatModel()
        self.assertEqual(m.respond("p", ["证据一"]), m.respond("p", ["证据一"]))


if __name__ == "__main__":
    unittest.main()
