# -*- coding: utf-8 -*-
"""mini_ragflow 单元测试包。

仅依赖 Python 标准库 ``unittest``；不联网、不 sleep、不使用随机数。
运行方式（教程根目录）：
    python3 -m unittest discover -s tests -t .
"""
import sys
from pathlib import Path

# 把工程根目录（tests 的上一级）加入 sys.path，保证 discover / 直接运行都能 import mini_ragflow
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
