"""任务 B 算法部分的路径与常量配置。

所有路径都可以通过环境变量覆盖，便于部署时把数据、模型产物与运行时文件
放到仓库外的目录。
"""

from __future__ import annotations

import os
from pathlib import Path

# 仓库根目录（algorithm/ 的上一级）
ROOT_DIR = Path(__file__).resolve().parent.parent

# MovieLens 100K 解压目录（内含 u.data、u.item 等）
DATA_DIR = Path(os.environ.get("MOVIELENS_DIR", str(ROOT_DIR / "data" / "ml-100k")))

# 训练产物目录（bundle.npz 与 metadata.json），按约定不入库
MODEL_DIR = Path(os.environ.get("ALGORITHM_MODEL_DIR", str(ROOT_DIR / "algorithm" / "models")))

# 运行时目录（在线用户 SQLite 数据库），不入库
RUNTIME_DIR = Path(os.environ.get("ALGORITHM_RUNTIME_DIR", str(ROOT_DIR / "algorithm" / "runtime")))
PROFILE_DB = Path(os.environ.get("ALGORITHM_PROFILE_DB", str(RUNTIME_DIR / "profiles.sqlite3")))

# 报告输出目录（对比表等，入库）
REPORT_DIR = Path(os.environ.get("ALGORITHM_REPORT_DIR", str(ROOT_DIR / "algorithm" / "reports")))

# 固定随机种子，保证训练与评估可复现
RANDOM_SEED = int(os.environ.get("ALGORITHM_SEED", "20270101"))

# SVD 隐因子数量
SVD_FACTORS = int(os.environ.get("ALGORITHM_SVD_FACTORS", "100"))

# 对已评分用户默认使用的算法：ItemCF 或 SVD
DEFAULT_RECOMMEND_ALGO = os.environ.get("ALGORITHM_DEFAULT_ALGO", "SVD")

# MovieLens 100K 官方下载地址
DATA_URL = "https://files.grouplens.org/datasets/movielens/ml-100k.zip"
