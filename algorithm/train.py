"""训练、评估并导出模型产物与模型效果对比表。

用法（在仓库根目录）：
    python -m algorithm.train
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Tuple

from . import config
from .artifacts import save_artifacts, utc_now
from .data import load_dataset
from .evaluation import evaluate_model, leave_one_out_split
from .models import ItemCFModel, MostPopularModel, SVDModel


def fit_models(
    ratings, n_users: int, n_items: int, *, factors: int, seed: int
) -> Tuple[MostPopularModel, ItemCFModel, SVDModel]:
    popular = MostPopularModel().fit(ratings, n_users, n_items)
    itemcf = ItemCFModel().fit(ratings, n_users, n_items)
    svd = SVDModel(n_factors=factors, seed=seed).fit(ratings, n_users, n_items)
    return popular, itemcf, svd


def _write_reports(
    report_dir: Path,
    results: List[Dict[str, Any]],
    *,
    dataset_meta: Dict[str, Any],
    eval_meta: Dict[str, Any],
    factors: int,
    seed: int,
) -> None:
    report_dir.mkdir(parents=True, exist_ok=True)
    generated_at = utc_now()
    comparison = {
        "dataset": dataset_meta,
        "evaluation": eval_meta,
        "hyperparameters": {"svdFactors": factors, "seed": seed},
        "results": results,
        "generatedAt": generated_at,
    }
    with open(report_dir / "model_comparison.json", "w", encoding="utf-8") as fh:
        json.dump(comparison, fh, ensure_ascii=False, indent=2)

    # 给 A 的看板接口 /api/dashboard/model-metrics 使用的最终数值
    dashboard_metrics = {
        "metrics": [
            {
                "algo": item["algo"],
                "precisionAt10": item["precisionAt10"],
                "recallAt10": item["recallAt10"],
            }
            for item in results
            if item["algo"] in ("ItemCF", "SVD")
        ],
        "generatedAt": generated_at,
    }
    with open(report_dir / "model_metrics.json", "w", encoding="utf-8") as fh:
        json.dump(dashboard_metrics, fh, ensure_ascii=False, indent=2)

    csv_fields = [
        "algo",
        "precisionAt10",
        "recallAt10",
        "hits",
        "evaluatedUsers",
        "catalogCoverageAt10",
    ]
    with open(report_dir / "model_comparison.csv", "w", encoding="utf-8-sig", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=csv_fields)
        writer.writeheader()
        for item in results:
            writer.writerow({key: item.get(key) for key in csv_fields})

    lines = [
        "# 模型效果对比表",
        "",
        f"> 数据：MovieLens 100K，{dataset_meta['nRatings']} 条评分、"
        f"{dataset_meta['nUsers']} 位用户、{dataset_meta['nItems']} 部电影。",
        ">",
        f"> 评估协议：{eval_meta['protocol']}。",
        ">",
        "> 指标：Precision@10 = 命中数 / 10（按用户平均）；"
        "Recall@10 = 命中数 / 1（按用户平均，即 Top-10 命中率）。",
        ">",
        f"> 训练/测试：训练集 {eval_meta['trainRatings']} 条，测试集 {eval_meta['testRatings']} 条；"
        f"评估用户数 {eval_meta['evaluatedUsers']}。",
        ">",
        f"> 超参数：随机种子 {seed}；SVD 隐因子数 {factors}；生成时间（UTC）{generated_at}。",
        ">",
        "> 说明：NCF 为选做项，本次未实现，故表中不含 NCF；MostPopular 为不个性化基线。",
        "",
        "| 算法 | Precision@10 | Recall@10 | Top-10 命中次数 / 评估用户数 | 推荐覆盖率@10 |",
        "|---|---:|---:|---:|---:|",
    ]
    for item in results:
        lines.append(
            "| {algo} | {precisionAt10:.6f} | {recallAt10:.6f} | {hits} / {evaluatedUsers} | "
            "{catalogCoverageAt10:.4f} |".format(**item)
        )
    lines += [
        "",
        "以上数值由 `python -m algorithm.train` 在本机实际训练与评估产生，未手工修改或伪造。",
        "",
        "## 统计口径说明",
        "",
        "- 每位用户按 timestamp 留出最后 1 条评分作为测试集，其余评分作为训练集；"
        "排序候选为训练集中该用户未评分的全部电影。",
        "- 因为测试集每位用户只有 1 条评分，Recall@10 等于命中率；"
        "Precision@10 = Recall@10 / 10。",
        "- `model_metrics.json` 是给看板接口使用的最终数值（ItemCF、SVD 两项）。",
        "",
    ]
    with open(report_dir / "model_comparison.md", "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines))


def main(argv: List[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="训练并评估 MovieLens 100K 推荐模型")
    parser.add_argument("--factors", type=int, default=config.SVD_FACTORS, help="SVD 隐因子数")
    parser.add_argument("--seed", type=int, default=config.RANDOM_SEED, help="随机种子")
    parser.add_argument("--data-dir", type=Path, default=config.DATA_DIR)
    parser.add_argument("--model-dir", type=Path, default=config.MODEL_DIR)
    parser.add_argument("--report-dir", type=Path, default=config.REPORT_DIR)
    args = parser.parse_args(argv)

    dataset = load_dataset(args.data_dir)
    ratings = dataset.ratings
    if not len(ratings):
        print("评分数据为空，无法训练", file=sys.stderr)
        return 1
    n_users, n_items = dataset.n_users, dataset.n_items
    print(
        f"数据：{len(ratings)} 条评分 / {n_users} 位用户 / {n_items} 部电影；"
        f"清洗统计：{dataset.cleaning}"
    )
    print(
        f"全局均分：{ratings[:, 2].mean():.4f}；"
        f"稀疏度：{len(ratings) / (n_users * n_items):.2%}"
    )

    train, test, eval_meta = leave_one_out_split(ratings)
    print(f"评估划分：训练 {len(train)} 条，测试 {len(test)} 条（每位用户留出最后 1 条）")

    eval_results: List[Dict[str, Any]] = []
    eval_models = [
        MostPopularModel(),
        ItemCFModel(),
        SVDModel(n_factors=args.factors, seed=args.seed),
    ]
    for model in eval_models:
        model.fit(train, n_users, n_items)
        result = evaluate_model(model, train, test, n_items, k=10)
        eval_results.append(result)
        print(
            f"[评估] {result['algo']}: Precision@10={result['precisionAt10']:.6f}, "
            f"Recall@10={result['recallAt10']:.6f}, 命中 {result['hits']}/{result['evaluatedUsers']}"
        )

    print("在全量数据上重新训练线上模型 ...")
    popular, itemcf, svd = fit_models(
        ratings, n_users, n_items, factors=args.factors, seed=args.seed
    )
    dataset_meta = {
        "name": "MovieLens 100K",
        "nUsers": int(n_users),
        "nItems": int(n_items),
        "nRatings": int(len(ratings)),
        "globalMean": float(ratings[:, 2].mean()),
        "cleaning": dataset.cleaning,
    }
    save_artifacts(
        args.model_dir,
        popular=popular,
        itemcf=itemcf,
        svd=svd,
        metadata={
            "dataset": dataset_meta,
            "seed": int(args.seed),
            "defaultAlgo": config.DEFAULT_RECOMMEND_ALGO,
            "itemcfTopK": int(itemcf.top_k),
            "evaluation": eval_meta,
            "metrics": eval_results,
        },
    )
    _write_reports(
        args.report_dir,
        eval_results,
        dataset_meta=dataset_meta,
        eval_meta=eval_meta,
        factors=int(svd.n_factors),
        seed=int(args.seed),
    )
    print(f"模型产物已保存：{args.model_dir}")
    print(f"模型效果对比表已生成：{args.report_dir / 'model_comparison.md'}")
    print(f"看板指标 JSON：{args.report_dir / 'model_metrics.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
