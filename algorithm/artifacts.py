"""训练产物的保存与加载（模型文件按约定不提交到仓库）。"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict

import numpy as np

BUNDLE_NAME = "recommender_bundle.npz"
METADATA_NAME = "training_metadata.json"


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def save_artifacts(
    model_dir: Path,
    *,
    popular: Any,
    itemcf: Any,
    svd: Any,
    metadata: Dict[str, Any],
) -> Path:
    """保存线上服务所需的全部参数。"""
    directory = Path(model_dir)
    directory.mkdir(parents=True, exist_ok=True)
    bundle_path = directory / BUNDLE_NAME
    np.savez(
        bundle_path,
        item_similarity=itemcf.similarity.astype(np.float32),
        svd_vt=svd.vt.astype(np.float32),
        popular_counts=popular.counts.astype(np.int64),
        global_mean=np.array(float(popular.global_mean), dtype=np.float64),
    )
    payload = dict(metadata)
    payload["savedAt"] = utc_now()
    payload["svdFactors"] = int(svd.n_factors)
    payload["nItems"] = int(popular.n_items)
    with open(directory / METADATA_NAME, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, ensure_ascii=False, indent=2)
    return bundle_path


def load_artifacts(model_dir: Path) -> Dict[str, Any]:
    """加载训练产物。"""
    directory = Path(model_dir)
    bundle_path = directory / BUNDLE_NAME
    if not bundle_path.exists():
        raise FileNotFoundError(
            f"未找到模型产物：{bundle_path}。请先运行：python -m algorithm.train"
        )
    with np.load(bundle_path, allow_pickle=False) as data:
        artifacts = {
            "item_similarity": data["item_similarity"].astype(np.float64),
            "svd_vt": data["svd_vt"].astype(np.float64),
            "popular_counts": data["popular_counts"].astype(np.int64),
            "global_mean": float(data["global_mean"]),
        }
    metadata: Dict[str, Any] = {}
    metadata_path = directory / METADATA_NAME
    if metadata_path.exists():
        with open(metadata_path, "r", encoding="utf-8") as fh:
            metadata = json.load(fh)
    artifacts["metadata"] = metadata
    return artifacts
