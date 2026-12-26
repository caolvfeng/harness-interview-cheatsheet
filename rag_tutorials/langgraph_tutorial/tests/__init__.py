# -*- coding: utf-8 -*-
"""mini_langgraph 单元测试包。

仅依赖 mini_langgraph 与 Python 标准库；不导入 langgraph / langchain。
运行方式（教程根目录）：
    python -m unittest discover -s tests -t .
"""
import os
import sys

# 把教程根目录（tests 的上一级）加入 sys.path，保证 discover / 直接运行都能 import mini_langgraph
_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)
