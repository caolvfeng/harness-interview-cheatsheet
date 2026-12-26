# -*- coding: utf-8 -*-
"""demo_09_quality_control —— 第 9 章：合成测试集的质量检查流程。

展示什么：
1. 从知识图谱 ``generate_testset`` 合成 6 条样本后，按 ``user_input`` 归一化做去重；
2. 用 token 重合阈值（≥0.5）在固定 CORPUS 上判定每条样本的可答性；
3. 把「不可答或重复」的样本进入人工复核队列（pending），其余自动通过（auto_pass）；
4. 规则化 PII 检测（手机号 / 身份证样式虚构串）与脱敏后文本。

对应讲义：第 9 章 §三、§四；真实锚点对照 ``src/ragas/testset/synthesizers/generate.py``。

口径边界：真实 ragas v0.4.4（commit 8c63f10d，只读源码、本教程未安装未运行）没有内置的
去重 / 可答性 / 隐私脱敏模块；本 demo 的整套质控流程是 mini 教学补充，真实侧只提供图谱
（``graph.py``）与 transform（``transforms.py``）能力，复核与脱敏需在评测链路外自建。
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "demos"))
sys.path.insert(0, str(ROOT))

from _support import CORPUS, kv, make_graph, section  # noqa: E402
from mini_ragas import generate_testset, token_overlap_ratio, tokenize  # noqa: E402

#: 手机号样式（1[3-9] 开头的 11 位；教学虚构串，不对应真实号码）。
PHONE_RE = re.compile(r"1[3-9]\d{9}")
#: 身份证样式（17 位数字 + 数字/X；教学虚构串，不对应真实证件）。
ID_RE = re.compile(r"\d{17}[\dXx]")
#: PII 合并正则：优先匹配 18 位身份证，避免身份证内部数字被手机号规则截获。
PII_RE = re.compile(r"\d{17}[\dXx]|1[3-9]\d{9}")
#: 可答性判定的 token 重合阈值（与 mini_ragas 默认 OVERLAP_THRESHOLD 一致，0.5）。
ANSWER_THRESHOLD = 0.5


def _normalize(text: str) -> str:
    """归一化用户提问：去首尾空白、转小写、压缩空白，用于重复判定。"""
    return re.sub(r"\s+", " ", (text or "").strip().lower())


def _answerable(user_input: str) -> tuple[bool, str, float]:
    """在 CORPUS 各文档上计算 query token 被文档覆盖的最大重合比。

    Returns:
        (是否可答, 命中文档 doc_id, 最大重合比)。
    """
    query_tokens = tokenize(user_input)
    best_ratio, best_doc = 0.0, ""
    for doc in CORPUS:
        ratio = token_overlap_ratio(query_tokens, tokenize(doc["text"]))
        if ratio > best_ratio:
            best_ratio, best_doc = ratio, doc["doc_id"]
    return best_ratio >= ANSWER_THRESHOLD, best_doc, round(best_ratio, 6)


def _detect_pii(text: str) -> list[dict]:
    """返回文本中的 PII 命中列表（标签 + 匹配串）；18 位判为身份证，11 位判为手机号。"""
    hits: list[dict] = []
    for match in PII_RE.finditer(text):
        token = match.group(0)
        hits.append({"kind": "id_card" if len(token) == 18 else "phone", "match": token})
    return hits


def _mask_pii(text: str) -> str:
    """先遮身份证、再遮手机号，返回脱敏文本。"""
    text = ID_RE.sub("<PII:id_card>", text)
    text = PHONE_RE.sub("<PII:phone>", text)
    return text


def main() -> None:
    print("demo_09_quality_control — 合成测试集的去重 / 可答性 / 人工复核 / 隐私授权")

    print(section("1. 合成样本（mini 规则化近似，非真实 LLM 生成）"))
    kg = make_graph()
    testset = generate_testset(
        kg, testset_size=6, distributions={"single_hop_specific": 1.0}
    )
    rows = [dict(row) for row in testset.to_list()]
    print(kv("synthesized", len(rows)))
    for index, row in enumerate(rows):
        print(kv(f"sample_{index}", row["user_input"]))

    print(section("2. 去重：按归一化后的 user_input 统计重复"))
    # 本地再造 2 条重复样本（复制第 1、3 条），演示去重前后条数变化。
    extended = list(rows) + [dict(rows[0]), dict(rows[2])]
    seen: set[str] = set()
    duplicated_keys: list[str] = []
    for row in extended:
        key = _normalize(row["user_input"])
        if key in seen:
            duplicated_keys.append(key)
        else:
            seen.add(key)
    deduped: list[dict] = []
    for row in extended:
        if any(_normalize(row["user_input"]) == _normalize(r["user_input"]) for r in deduped):
            continue
        deduped.append(row)
    print(kv("before", len(extended)))
    print(kv("duplicate_keys", sorted(set(duplicated_keys))))
    print(kv("after_dedup", len(deduped)))

    print(section("3. 可答性：query token 能否在某篇 CORPUS 文档上以 ≥0.5 重合"))
    answerable_rows: list[dict] = []
    unanswerable = 0
    for index, row in enumerate(deduped):
        ok, doc_id, ratio = _answerable(row["user_input"])
        if not ok:
            unanswerable += 1
        answerable_rows.append({"user_input": row["user_input"], "answerable": ok,
                                "best_doc": doc_id, "overlap": ratio})
        print(kv(f"row_{index}", {"answerable": ok, "best_doc": doc_id, "overlap": ratio}))
    print(kv("unanswerable_count", unanswerable))

    print(section("4. 人工复核队列：不可答或重复 → pending，其余 auto_pass"))
    duplicated_set = {_normalize(k) for k in duplicated_keys}
    review: list[dict] = []
    pending = auto_pass = 0
    for row in answerable_rows:
        is_dup = _normalize(row["user_input"]) in duplicated_set
        status = "pending" if (not row["answerable"] or is_dup) else "auto_pass"
        if status == "pending":
            pending += 1
        else:
            auto_pass += 1
        review.append({"user_input": row["user_input"], "review_status": status})
        print(kv("review", {"user_input": row["user_input"], "review_status": status}))
    print(kv("pending", pending))
    print(kv("auto_pass", auto_pass))

    print(section("5. 隐私授权：PII 规则检测与脱敏（教学虚构串）"))
    pii_rows = list(extended)
    # 本地注入一条含虚构手机号 / 身份证的样本，演示命中与脱敏。
    pii_rows.append({
        "user_input": "请联系客户 13812345678（证件 44030019900101123X）核实配送合同",
    })
    total_hits = 0
    masked_lines: list[dict] = []
    for row in pii_rows:
        hits = _detect_pii(row["user_input"])
        total_hits += len(hits)
        if hits:
            masked_lines.append({"original": row["user_input"], "masked": _mask_pii(row["user_input"]),
                                "hits": hits})
    print(kv("pii_hit_count", total_hits))
    for line in masked_lines:
        print(kv("masked", line))

    print(section("结论"))
    print("- 去重以归一化后的 user_input 为准；合成循环填充时同一实体可能被重复采样。")
    print("- 可答性是规则化近似：token 重合 ≥0.5 判为可答，低于阈值的样本进人工复核队列。")
    print("- 质控流程（去重 / 复核 / PII 脱敏）在真实 ragas v0.4.4 中需在评测链路外自建；"
          "mini 本案例仅演示流程与字段口径。")


if __name__ == "__main__":
    main()
