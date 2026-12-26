"""全局常量与默认口径：版本、合法列名、指标 / 执行器默认值。

真实源码锚点
------------
- 默认值对齐真实侧 v0.4.4：``RunConfig``（``run_config.py#L46-L53``）
  timeout=180 / max_retries=10 / max_wait=60 / max_workers=16 / seed=42；
  ``evaluate()``（``evaluation.py#L349-L366``）raise_exceptions=False /
  show_progress=True / batch_size=None / token_usage_parser=None；
  AnswerRelevancy ``strictness=3``；AnswerCorrectness ``weights=(0.75, 0.25)``；
  默认指标 4 个（``evaluation.py#L139-L144``）；合成 ``num_personas=3``。

mini 简化点
-----------
- 常量集中在本模块，执行器 / 指标 / 评测入口只读取这里的默认值，保证
  讲义中的默认值口径与源码逐字一致；mini 不读取环境变量、不做版本探测。
"""

from __future__ import annotations

#: mini 包版本（教学镜像自报版本；真实侧版本由 setuptools_scm 构建期生成）。
__version__: str = "0.1.0"

#: 真实侧基线标签（CORPUS 登记，仅作文档锚点，mini 不联网校验）。
REAL_BASELINE_VERSION: str = "0.4.4"
REAL_BASELINE_COMMIT: str = "8c63f10d500c44efbf24fdb9e2920de2104c321c"

#: 合法样本字段（对应真实侧 ``metrics/base.py#L41-L48`` ``VALID_COLUMNS``）。
#: 注意：样本对象上的字段名是 ``rubrics``（dataset_schema.py#L94），基类合法
#: 列名写作 ``rubric``，两个口径不在此处混用。
VALID_COLUMNS: tuple[str, ...] = (
    "user_input",
    "retrieved_contexts",
    "reference_contexts",
    "response",
    "reference",
    "rubric",
)

#: v1 旧列名 → v2 标准列名（对应真实侧 ``utils.py#L213-L218``）。
REQUIRED_COLS_V1: dict[str, str] = {
    "question": "user_input",
    "contexts": "retrieved_contexts",
    "answer": "response",
    "ground_truth": "reference",
}

# ---------------------------------------------------------------------------
# 执行器 / 运行配置默认值（对齐真实侧 RunConfig）
# ---------------------------------------------------------------------------

#: 单条任务超时（秒），真实侧 ``run_config.py`` timeout=180。
DEFAULT_TIMEOUT: int = 180
#: 最大重试次数，真实侧 max_retries=10。
DEFAULT_MAX_RETRIES: int = 10
#: 重试退避上限（秒），真实侧 max_wait=60。
DEFAULT_MAX_WAIT: int = 60
#: 默认并发 worker 数，真实侧 max_workers=16。
DEFAULT_MAX_WORKERS: int = 16
#: 随机种子，真实侧 seed=42；mini 所有随机源都由该种子派生。
DEFAULT_SEED: int = 42

# ---------------------------------------------------------------------------
# 指标默认值
# ---------------------------------------------------------------------------

#: AnswerRelevancy 反向生成问题条数（真实侧 strictness=3，不是 5）。
DEFAULT_STRICTNESS: int = 3
#: AnswerCorrectness 权重 (factuality, semantic similarity)，顺序不可对调。
DEFAULT_WEIGHTS: tuple[float, float] = (0.75, 0.25)
#: Faithfulness / ContextRecall 等规则化比对的 token 重合阈值（mini 近似口径）。
DEFAULT_OVERLAP_THRESHOLD: float = 0.5
#: 实体召回比对时单个实体最短字符长度（过滤标点噪声）。
MIN_ENTITY_CHARS: int = 2
#: 合成测试集默认角色数（真实侧 num_personas=3）。
DEFAULT_NUM_PERSONAS: int = 3
#: HashEmbedding 确定性向量维度（真实侧维度由 embedding 模型返回，mini 固定）。
DEFAULT_EMBEDDING_DIM: int = 32

#: evaluate() 未指定 metrics 时的默认指标（4 个，顺序与真实侧一致）。
DEFAULT_METRICS: tuple[str, ...] = (
    "answer_relevancy",
    "context_precision",
    "faithfulness",
    "context_recall",
)

#: AnswerRelevancy 判定 noncommittal（含糊）的占位词表（mini 规则化近似）。
NONCOMMITTAL_WORDS: frozenset[str] = frozenset(
    {
        "unknown",
        "uncertain",
        "maybe",
        "perhaps",
        "not sure",
        "无法确定",
        "不知道",
        "不确定",
        "可能",
        "也许",
    }
)

#: 文本切分标点（中英文句号 / 问号 / 感叹号 / 分号）。
SENTENCE_DELIMITERS: str = "。！？；!?;"

#: 停用词表（mini 规则化近似，仅用于实体 / 关键词归一，不做完整分词）。
STOPWORDS: frozenset[str] = frozenset(
    {
        "the",
        "a",
        "an",
        "is",
        "are",
        "was",
        "were",
        "of",
        "in",
        "on",
        "and",
        "or",
        "to",
        "for",
        "with",
        "that",
        "this",
        "it",
        "its",
        "as",
        "by",
        "at",
        "from",
        "which",
        "who",
        "what",
        "我们",
        "你们",
        "他们",
        "的",
        "了",
        "在",
        "是",
        "和",
        "与",
        "或",
        "为",
        "对",
        "把",
        "被",
        "以及",
        "一个",
        "一种",
    }
)
