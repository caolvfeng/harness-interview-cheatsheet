# -*- coding: utf-8 -*-
"""tests/test_10_real_parity.py

mini_haystack 与真实 haystack 3.6.0 的同输入对照（差分测试）。
所有断言都基于相同语料、相同参数分别跑 mini 与真实侧，逐项比对：
  Document.id / to_dict、TextFileToDocument、DocumentCleaner、DocumentSplitter（word overlap / passage / ids / source_id）、
  MockDocumentEmbedder / MockTextEmbedder、BM25（BM25L / BM25Okapi × scale_score）、EmbeddingRetriever（dot/cosine）、
  DocumentJoiner（3 模式 × weights）、LostInTheMiddleRanker、PromptBuilder、ChatPromptBuilder、MockChatGenerator、
  AnswerBuilder（expand False/True）、MetadataRouter、ConditionalRouter、MRR / Recall / AEM、JsonSchemaValidator、
  Pipeline.to_dict 顶层键、@tool、Agent 角色序列与末条文本。

若环境未安装 haystack-ai，则整体 skip（mini 侧单测在 test_01..09 已覆盖）。

运行：python -m unittest discover -s tests -t .
"""
from __future__ import annotations

import os
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import mini_haystack as mh  # noqa: E402

try:
    import haystack  # type: ignore
    from haystack import Document as RDocument, Pipeline as RPipeline  # type: ignore
    from haystack.components.builders import AnswerBuilder as RAns, ChatPromptBuilder as RChatPrompt, PromptBuilder as RPrompt  # type: ignore
    from haystack.components.converters.txt import TextFileToDocument as RTxt  # type: ignore
    from haystack.components.embedders import MockDocumentEmbedder as RMockDocEmb, MockTextEmbedder as RMockTextEmb  # type: ignore
    from haystack.components.evaluators import AnswerExactMatchEvaluator as REM, DocumentMRREvaluator as RMRR, DocumentRecallEvaluator as RRecall  # type: ignore
    from haystack.components.generators.chat import MockChatGenerator as RGen  # type: ignore
    from haystack.components.joiners import DocumentJoiner as RJoiner  # type: ignore
    from haystack.components.preprocessors import DocumentCleaner as RCleaner, DocumentSplitter as RSplitter  # type: ignore
    from haystack.components.rankers import LostInTheMiddleRanker as RLost  # type: ignore
    from haystack.components.retrievers.in_memory import InMemoryBM25Retriever as RBM25, InMemoryEmbeddingRetriever as REMB  # type: ignore
    from haystack.components.routers import ConditionalRouter as RCR, MetadataRouter as RMR  # type: ignore
    from haystack.components.validators import JsonSchemaValidator as RVal  # type: ignore
    from haystack.components.writers import DocumentWriter as RWriter  # type: ignore
    from haystack.dataclasses import ChatMessage as RChatMessage, ChatRole as RChatRole, ToolCall as RToolCall  # type: ignore
    from haystack.document_stores.in_memory import InMemoryDocumentStore as RStore  # type: ignore
    from haystack.tools import tool as rtool  # type: ignore

    REAL_OK = haystack.__version__.startswith("3.6")
except Exception:  # pragma: no cover
    REAL_OK = False

CORPUS = [
    ("线束选型需核对端子与护套的匹配，端子压接高度是关键参数。", {"cat": "线束", "dept": "成本工程", "year": 2025}),
    ("BOM 成本测算包含材料费、工序费与物流费三部分。", {"cat": "BOM", "dept": "成本工程", "year": 2025}),
    ("铜价上涨会推高线束材料成本，报价评审需关注铜价联动条款。", {"cat": "线束", "dept": "采购", "year": 2026}),
    ("物流费率按运输距离与包装体积分档计价。", {"cat": "物流", "dept": "采购", "year": 2026}),
    ("线束报价需拆分铜价、胶料、端子与人工四项。", {"cat": "线束", "dept": "采购", "year": 2026}),
    ("成本预测模型以历史 BOM 与铜价为输入，输出季度目标成本。", {"cat": "预测", "dept": "成本工程", "year": 2026}),
]


def rd():
    return [RDocument(content=c, meta=dict(m)) for c, m in CORPUS]


def md():
    return [mh.Document(content=c, meta=dict(m)) for c, m in CORPUS]


def r6(x):
    return round(x, 6) if isinstance(x, float) else x


@unittest.skipUnless(REAL_OK, "需要已安装 haystack-ai 3.6.0")
class TestRealParity(unittest.TestCase):
    def test_document_id_and_to_dict(self):
        self.assertEqual([d.id for d in rd()], [d.id for d in md()])
        self.assertEqual(rd()[0].to_dict(flatten=True), md()[0].to_dict(flatten=True))
        self.assertEqual(sorted(rd()[0].to_dict(flatten=False).keys()), sorted(md()[0].to_dict(flatten=False).keys()))

    def test_converter_and_cleaner(self):
        with tempfile.TemporaryDirectory() as tmp:
            fp = os.path.join(tmp, "线束报价.txt")
            Path(fp).write_text(CORPUS[0][0], encoding="utf-8-sig")
            r = RTxt().run(sources=[fp])["documents"]
            m = mh.TextFileToDocument().run(sources=[fp])["documents"]
            self.assertEqual([(d.content, d.meta, d.id) for d in r], [(d.content, d.meta, d.id) for d in m])
        raw = ["  线束 报价\t\t明细\n\n\n第一行  \n  第二行  ", "   "]
        kw = dict(remove_extra_whitespaces=True, remove_empty_lines=True, strip_whitespaces=True)
        r = RCleaner(**kw).run(documents=[RDocument(content=c) for c in raw])["documents"]
        m = mh.DocumentCleaner(**kw).run(documents=[mh.Document(content=c) for c in raw])["documents"]
        self.assertEqual([(d.content, d.meta) for d in r], [(d.content, d.meta) for d in m])

    def test_splitter_word_and_passage(self):
        text = "线束选型 需核对 端子 与 护套 的匹配 端子压接高度 是 关键 参数 铜价 波动 影响 线束 报价 评审"
        r = RSplitter(split_by="word", split_length=6, split_overlap=2).run(documents=[RDocument(content=text + " ", meta={"src": "t"})])["documents"]
        m = mh.DocumentSplitter(split_by="word", split_length=6, split_overlap=2).run(documents=[mh.Document(content=text + " ", meta={"src": "t"})])["documents"]
        self.assertEqual([d.content for d in r], [d.content for d in m])
        self.assertEqual([d.id for d in r], [d.id for d in m])
        self.assertEqual([d.meta["split_idx_start"] for d in r], [d.meta["split_idx_start"] for d in m])
        self.assertEqual([d.meta.get("_split_overlap") for d in r], [d.meta.get("_split_overlap") for d in m])
        r2 = RSplitter(split_by="passage", split_length=2, split_overlap=0).run(documents=[RDocument(content="a。\n\nb。\n\nc。")])["documents"]
        m2 = mh.DocumentSplitter(split_by="passage", split_length=2, split_overlap=0).run(documents=[mh.Document(content="a。\n\nb。\n\nc。")])["documents"]
        self.assertEqual([d.content for d in r2], [d.content for d in m2])

    def test_embedders(self):
        re_ = RMockDocEmb(dimension=8).run(documents=rd())
        me_ = mh.MockDocumentEmbedder(dimension=8).run(documents=md())
        self.assertEqual([d.embedding for d in re_["documents"]], [d.embedding for d in me_["documents"]])
        self.assertEqual(re_["meta"], me_["meta"])
        self.assertEqual(RMockTextEmb(dimension=8).run("铜价 线束")["embedding"], mh.MockTextEmbedder(dimension=8).run("铜价 线束")["embedding"])
        self.assertEqual(RMockTextEmb(dimension=8).run("铜价 线束")["meta"], mh.MockTextEmbedder(dimension=8).run("铜价 线束")["meta"])

    def test_bm25_all_modes(self):
        for algo in ("BM25L", "BM25Okapi"):
            rs, ms = RStore(bm25_algorithm=algo), mh.InMemoryDocumentStore(bm25_algorithm=algo)
            rs.write_documents(rd())
            ms.write_documents(md())
            for scale in (False, True):
                r = RBM25(document_store=rs, top_k=5, scale_score=scale).run(query="铜价 线束 报价")["documents"]
                m = mh.InMemoryBM25Retriever(document_store=ms, top_k=5, scale_score=scale).run(query="铜价 线束 报价")["documents"]
                self.assertEqual([d.id for d in r], [d.id for d in m])
                self.assertEqual([r6(d.score) for d in r], [r6(d.score) for d in m])

    def test_embedding_retriever(self):
        rstore, mstore = RStore(), mh.InMemoryDocumentStore()
        rstore.write_documents(RMockDocEmb(dimension=8).run(documents=rd())["documents"])
        mstore.write_documents(mh.MockDocumentEmbedder(dimension=8).run(documents=md())["documents"])
        rq = RMockTextEmb(dimension=8).run("铜价 线束")["embedding"]
        mq = mh.MockTextEmbedder(dimension=8).run("铜价 线束")["embedding"]
        for fn in ("dot_product", "cosine"):
            rs, ms = RStore(embedding_similarity_function=fn), mh.InMemoryDocumentStore(embedding_similarity_function=fn)
            rs.write_documents(RMockDocEmb(dimension=8).run(documents=rd())["documents"])
            ms.write_documents(mh.MockDocumentEmbedder(dimension=8).run(documents=md())["documents"])
            for scale in (False, True):
                r = REMB(document_store=rs, top_k=5).run(query_embedding=rq, scale_score=scale)["documents"]
                m = mh.InMemoryEmbeddingRetriever(document_store=ms, top_k=5).run(query_embedding=mq, scale_score=scale)["documents"]
                self.assertEqual([d.id for d in r], [d.id for d in m])
                self.assertEqual([r6(d.score) for d in r], [r6(d.score) for d in m])

    def test_joiner_modes(self):
        rl = [[RDocument(content="a", id="1", score=0.9), RDocument(content="b", id="2", score=0.4)], [RDocument(content="b", id="2", score=0.8), RDocument(content="c", id="3", score=0.3)]]
        ml = [[mh.Document(content="a", id="1", score=0.9), mh.Document(content="b", id="2", score=0.4)], [mh.Document(content="b", id="2", score=0.8), mh.Document(content="c", id="3", score=0.3)]]
        for mode in ("concatenate", "merge", "reciprocal_rank_fusion"):
            for weights in (None, [0.3, 0.7]):
                r = RJoiner(join_mode=mode, weights=weights, top_k=3).run(documents=[list(x) for x in rl])["documents"]
                m = mh.DocumentJoiner(join_mode=mode, weights=weights, top_k=3).run(documents=[list(x) for x in ml])["documents"]
                self.assertEqual([(d.id, r6(d.score)) for d in r], [(d.id, r6(d.score)) for d in m], f"{mode} {weights}")

    def test_ranker(self):
        rdocs = [RDocument(content=f"doc{i} " * (i + 1), id=str(i + 1), score=1 - i * 0.1) for i in range(6)]
        mdocs = [mh.Document(content=f"doc{i} " * (i + 1), id=str(i + 1), score=1 - i * 0.1) for i in range(6)]
        for kw in ({}, {"top_k": 5}, {"word_count_threshold": 10}):
            self.assertEqual([d.id for d in RLost(**kw).run(documents=list(rdocs))["documents"]], [d.id for d in mh.LostInTheMiddleRanker(**kw).run(documents=list(mdocs))["documents"]])

    def test_prompt_builders(self):
        tpl = "资料：{% for d in documents %}[{{ loop.index }}] {{ d.content }}\n{% endfor %}问题：{{ query }}"
        self.assertEqual(RPrompt(template=tpl).run(documents=rd()[:2], query="铜价影响？")["prompt"], mh.PromptBuilder(template=tpl).run(documents=md()[:2], query="铜价影响？")["prompt"])
        rtpl = [RChatMessage.from_system("你是成本工程师"), RChatMessage.from_user("问题：{{ query }}")]
        mtpl = [mh.ChatMessage.from_system("你是成本工程师"), mh.ChatMessage.from_user("问题：{{ query }}")]
        self.assertEqual([(x.role.value, x.text) for x in RChatPrompt(template=rtpl).run(query="q")["prompt"]], [(x.role.value, x.text) for x in mh.ChatPromptBuilder(template=mtpl).run(query="q")["prompt"]])

    def test_mock_generator(self):
        rm = RGen(responses=["线束成本受铜价影响[1]。"]).run(messages=[RChatMessage.from_user("问题")])["replies"][0]
        mm = mh.MockChatGenerator(responses=["线束成本受铜价影响[1]。"]).run(messages=[mh.ChatMessage.from_user("问题")])["replies"][0]
        self.assertEqual((rm.text, rm.meta, rm.role.value), (mm.text, mm.meta, mm.role.value))
        chunks_r, chunks_m = [], []
        RGen(responses=["线束 成本 受铜价影响"]).run(messages=[RChatMessage.from_user("q")], streaming_callback=chunks_r.append)
        mh.MockChatGenerator(responses=["线束 成本 受铜价影响"]).run(messages=[mh.ChatMessage.from_user("q")], streaming_callback=chunks_m.append)
        self.assertEqual([c.content for c in chunks_r], [c.content for c in chunks_m])

    def test_answer_builder(self):
        reply_text = "线束成本受铜价影响[1]，报价需看联动条款[2-3]。"
        rgen = RGen(responses=[reply_text]).run(messages=[RChatMessage.from_user("q")])
        mgen = mh.MockChatGenerator(responses=[reply_text]).run(messages=[mh.ChatMessage.from_user("q")])
        for exp in (False, True):
            r = RAns(reference_pattern=r"\[(\d+)\]", expand_reference_ranges=exp).run(query="q", replies=rgen["replies"], meta=[rgen["replies"][0].meta], documents=rd()[:4])["answers"][0]
            m = mh.AnswerBuilder(reference_pattern=r"\[(\d+)\]", expand_reference_ranges=exp).run(query="q", replies=mgen["replies"], meta=[mgen["replies"][0].meta], documents=md()[:4])["answers"][0]
            self.assertEqual(r.data, m.data)
            self.assertEqual([(d.meta.get("referenced"), d.meta.get("source_index")) for d in r.documents], [(d.meta.get("referenced"), d.meta.get("source_index")) for d in m.documents])
            self.assertEqual(sorted(r.meta.keys()), sorted(m.meta.keys()))

    def test_routers(self):
        rules = {"wire": {"field": "meta.cat", "operator": "==", "value": "线束"}, "y26": {"field": "meta.year", "operator": ">=", "value": 2026}}
        r = RMR(rules=rules).run(documents=rd())
        m = mh.MetadataRouter(rules=rules).run(documents=md())
        self.assertEqual({k: [d.id for d in v] for k, v in r.items()}, {k: [d.id for d in v] for k, v in m.items()})
        routes = [{"condition": "{{ query | length > 4 }}", "output": "{{ query | upper }}", "output_name": "long_query", "output_type": str},
                  {"condition": "{{ True }}", "output": "{{ query }}", "output_name": "short_query", "output_type": str}]
        for q in ("铜价联动条款", "铜价"):
            self.assertEqual(RCR(routes=[dict(x) for x in routes]).run(query=q), mh.ConditionalRouter(routes=[dict(x) for x in routes]).run(query=q))

    def test_evaluators_and_validator(self):
        gt_r = [[RDocument(content="a"), RDocument(content="b", id="x")], [RDocument(content="c")]]
        ret_r = [[RDocument(content="b", id="x"), RDocument(content="a")], [RDocument(content="d")]]
        gt_m = [[mh.Document(content="a"), mh.Document(content="b", id="x")], [mh.Document(content="c")]]
        ret_m = [[mh.Document(content="b", id="x"), mh.Document(content="a")], [mh.Document(content="d")]]
        self.assertEqual(RMRR().run(ground_truth_documents=gt_r, retrieved_documents=ret_r), mh.DocumentMRREvaluator().run(ground_truth_documents=gt_m, retrieved_documents=ret_m))
        for mode in ("single_hit", "multi_hit"):
            self.assertEqual(RRecall(mode=mode).run(ground_truth_documents=gt_r, retrieved_documents=ret_r), mh.DocumentRecallEvaluator(mode=mode).run(ground_truth_documents=gt_m, retrieved_documents=ret_m))
        self.assertEqual(REM().run(ground_truth_answers=["3.0%", "abc"], predicted_answers=["3.0%", "ABC"]), mh.AnswerExactMatchEvaluator().run(ground_truth_answers=["3.0%", "abc"], predicted_answers=["3.0%", "ABC"]))
        schema = {"type": "object", "properties": {"name": {"type": "string"}, "age": {"type": "integer"}}, "required": ["name", "age"]}
        for payload in ('{"name":"x","age":3}', '{"name":"x"}'):
            r = RVal(json_schema=schema).run(messages=[RChatMessage.from_assistant(payload)])
            m = mh.JsonSchemaValidator(json_schema=schema).run(messages=[mh.ChatMessage.from_assistant(payload)])
            self.assertEqual((sorted(r.keys()), [len(v) for v in r.values()]), (sorted(m.keys()), [len(v) for v in m.values()]))

    def test_pipeline_to_dict_and_tool_and_agent(self):
        rp = RPipeline(); rp.add_component("gen", RGen(responses=["ok"]))
        mp = mh.Pipeline(); mp.add_component("gen", mh.MockChatGenerator(responses=["ok"]))
        self.assertEqual(sorted(rp.to_dict().keys()), sorted(mp.to_dict().keys()))
        self.assertEqual(rp.to_dict()["components"]["gen"]["type"], "haystack.components.generators.chat.mock.MockChatGenerator")
        self.assertTrue(mp.to_dict()["components"]["gen"]["type"].startswith("mini_haystack."))

        @rtool
        def rcalc(material_cost: float, process_cost: float) -> float:
            """BOM 成本求和（材料费 + 工序费）。"""
            return material_cost + process_cost

        @mh.tool
        def mcalc(material_cost: float, process_cost: float) -> float:
            """BOM 成本求和（材料费 + 工序费）。"""
            return material_cost + process_cost

        self.assertEqual(rcalc.parameters, mcalc.parameters)
        self.assertEqual(rcalc.description, mcalc.description)
        self.assertEqual(rcalc.invoke(material_cost=1.5, process_cost=2.0), mcalc.invoke(material_cost=1.5, process_cost=2.0))

        from haystack.components.agents import Agent as RAgent
        from haystack.tools import Tool as RTool

        def rdecide(messages, tools):
            last = messages[-1]
            if last.role == RChatRole.TOOL:
                return f"合计={last.tool_call_result.result}"
            return RChatMessage.from_assistant(tool_calls=[RToolCall(tool_name="calc", arguments={"material_cost": 120.5, "process_cost": 30.0})])

        def mdecide(messages, tools):
            last = messages[-1]
            if last.role == mh.ChatRole.TOOL:
                return f"合计={last.tool_call_result.result}"
            return mh.ChatMessage.from_assistant(tool_calls=[mh.ToolCall(tool_name="calc", arguments={"material_cost": 120.5, "process_cost": 30.0})])

        rag = RAgent(chat_generator=RGen(response_fn=rdecide), tools=[RTool(name="calc", description="", parameters=rcalc.parameters, function=rcalc.function)])
        mag = mh.Agent(chat_generator=mh.MockChatGenerator(response_fn=mdecide), tools=[mh.Tool(name="calc", description="", parameters=mcalc.parameters, function=mcalc.function)])
        rr = rag.run(messages=[RChatMessage.from_user("算一下")])
        mr = mag.run(messages=[mh.ChatMessage.from_user("算一下")])
        self.assertEqual([x.role.value for x in rr["messages"]], [x.role.value for x in mr["messages"]])
        self.assertEqual(rr["last_message"].text, mr["last_message"].text)
        # 已知口径差：真实 Agent 额外返回 exit_reason/step_count/token_usage/tool_call_counts
        self.assertTrue({"exit_reason", "step_count", "token_usage", "tool_call_counts"} <= set(rr.keys()))
        self.assertEqual(sorted(mr.keys()), ["last_message", "messages"])


if __name__ == "__main__":
    unittest.main(verbosity=2)