# 算法服务（任务 B）

MovieLens 100K 上的电影推荐算法与 FastAPI 服务，供成员 A 的后端在
`http://localhost:8000` 调用。包含：数据读取与清洗、MostPopular / ItemCF / SVD
三个模型、离线评估、真实模型效果对比表、推荐理由、冷启动与在线评分同步。

> 交付物还包括 [需求分析报告](../docs/需求分析报告.md) 与
> [算法方案素材（给 A）](../docs/算法方案素材-给A.md)。

## 目录结构

| 路径 | 说明 |
|---|---|
| `algorithm/data.py` | 读取 `u.data` / `u.item`，清洗评分、解析英文片名与 18 个类型 |
| `algorithm/models/popular.py` | MostPopular：按评分人数排序，兜底与基线 |
| `algorithm/models/itemcf.py` | ItemCF：物品余弦相似度 + top-50 邻居 + 正向评分画像 |
| `algorithm/models/svd.py` | SVD（PureSVD）：原始评分矩阵截断 SVD，100 个隐因子 |
| `algorithm/evaluation.py` | 留一法划分、Precision@10 / Recall@10 |
| `algorithm/reasons.py` | 中文推荐理由生成 |
| `algorithm/profiles.py` | 在线注册用户资料的 SQLite 持久化 |
| `algorithm/recommender.py` | 推荐编排：用户路由、冷启动、兜底、同步校验 |
| `algorithm/service.py` | FastAPI 应用（对外推荐 + 内部同步接口） |
| `algorithm/train.py` | 训练、评估、导出模型产物与报告 |
| `algorithm/scripts/download_data.py` | 下载并解压 MovieLens 100K |
| `algorithm/reports/` | 模型效果对比表、指标 JSON（入库） |
| `algorithm/tests/` | 18 个单元/集成测试 |
| `algorithm/models/`、`algorithm/runtime/` | 模型产物与运行时数据库（按约定不入库） |

## 快速开始

以下命令都在**仓库根目录**执行（Windows PowerShell）：

```powershell
# 1. 创建虚拟环境并安装依赖（只在项目内写入，不动系统 Python）
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r algorithm\requirements.txt

# 2. 下载并解压 MovieLens 100K 到 data/ml-100k（约 5 MB，数据不入库）
.\.venv\Scripts\python.exe algorithm\scripts\download_data.py

# 3. 训练 + 离线评估（重新生成模型产物与 reports/ 下的对比表）
.\.venv\Scripts\python.exe -m algorithm.train

# 4. 启动推荐服务（默认 127.0.0.1:8000）
.\.venv\Scripts\python.exe -m uvicorn algorithm.service:app --host 127.0.0.1 --port 8000
```

服务是本地 HTTP 服务。演示前先完成训练，产物在 `algorithm/models/`，服务启动时加载；
若模型不存在会提示先运行 `python -m algorithm.train`。

## 模型效果（真实运行结果）

评估协议：MovieLens 100K 全量 100000 条评分、943 位用户、1682 部电影；每位用户按
timestamp 留出最后 1 条评分作测试集（训练 99057 条 / 测试 943 条），在训练集中该用户
未评分的全部电影里排序取 Top-10。

| 算法 | Precision@10 | Recall@10 | Top-10 命中次数 / 评估用户数 |
|---|---:|---:|---:|
| MostPopular（基线） | 0.004984 | 0.049841 | 47 / 943 |
| ItemCF | 0.007529 | 0.075292 | 71 / 943 |
| SVD（PureSVD，k=100） | 0.008696 | 0.086957 | 82 / 943 |

- 完整表格与口径：[reports/model_comparison.md](reports/model_comparison.md)
- 给看板接口的最终数值：[reports/model_metrics.json](reports/model_metrics.json)（含 `ItemCF`、`SVD`）
- 原始结果：[reports/model_comparison.json](reports/model_comparison.json)、[reports/model_comparison.csv](reports/model_comparison.csv)
- NCF 是交接文档中的选做项，本次未实现，表中不含 NCF；指标由 `python -m algorithm.train` 实际运行产生，未手工修改。

## 接口说明

### 1. 对外推荐接口（A 调用）

`GET /recommend?userId=<用户ID>&size=<条数>`

- `userId`：必填，正整数。`1～943` 为 MovieLens 数据集用户（使用其历史评分）；
  `>=1000` 为系统注册用户（使用 A 同步过来的评分与偏好）。
- `size`：可选，默认 10，范围 1～50。
- 成功返回 HTTP 200：

```json
{
  "algo": "SVD",
  "items": [
    {
      "itemId": 919,
      "title": "City of Lost Children, The (1995)",
      "score": 1.0,
      "reason": "因为你喜欢《Star Wars (1977)》，推荐同类冒险片"
    }
  ]
}
```

- 每项**只包含** `itemId`、`title`、`score`、`reason` 四个字段；`title` 是 MovieLens
  英文原片名；`score` 归一化到 0～1 且按降序返回；`reason` 是中文非空文本。
- 推荐排除了该用户已评分的电影（已收藏未评分的不排除），不重复，最多返回 `size` 条。
- `algo` 取值：`MostPopular`、`ItemCF`、`SVD`、`Preference`（NCF 未实现）。
  默认对已有评分的用户使用 `SVD`；可用环境变量 `ALGORITHM_DEFAULT_ALGO=ItemCF` 切换。
- 冷启动：注册用户有 `preferredGenres` 且无评分 → `Preference`（按偏好类型匹配并按热度排序）；
  无偏好或无匹配 → `MostPopular`。
- 参数非法返回 HTTP 400（`{"detail": "..."}`）。

`GET /health` 返回 `{"status": "UP"}`。

### 2. 内部同步接口（A 在评分/偏好变化后调用）

A 的数据库是用户数据的权威来源，B 维护一份持久化的推荐资料副本（SQLite，
`algorithm/runtime/profiles.sqlite3`，不入库）。只接受 `userId >= 1000` 的注册用户，
拒绝覆盖 MovieLens 用户 1～943。

| 方法与路径 | 请求体 | 说明 |
|---|---|---|
| `PUT /internal/users/{userId}/profile` | `{"preferredGenres": ["Sci-Fi"], "ratings": [{"itemId": 318, "rating": 5}]}` | 全量替换该用户的偏好与评分，适合首次接入/对账/重推 |
| `PUT /internal/users/{userId}/ratings/{itemId}` | `{"rating": 5}` | 单条评分写入或覆盖（幂等） |
| `PUT /internal/users/{userId}/preferences` | `{"preferredGenres": ["Action", "Comedy"]}` | 替换偏好类型 |
| `GET /internal/users/{userId}/profile` | — | 查看已同步资料（调试/对账），未同步返回 404 |

校验规则：`preferredGenres` 只允许接口文档第 6 节的 18 个英文类型（不含 `unknown`）；
`itemId` 必须存在于电影库；`rating` 必须是 1～5 的整数。校验失败返回 400。

推荐流程与 A 的对接顺序建议：

1. A 将评分/偏好写入自己的数据库并提交；
2. A 调用 B 的增量同步接口（或全量 `profile`），成功后返回给前端；
3. C 刷新页面重新请求 A 的 `/api/recommendations`，A 再调用 B 的 `/recommend`，
   此时 B 已能读取到最新评分，推荐随评分变化，且已评分电影被排除；
4. 若 B 不可用或 2 秒超时，A 用热门推荐兜底（HTTP 200，`algo=MostPopular`）；
   B 恢复后 A 可重试同步或重推该用户的全量 `profile` 对账。

> 当前内部同步接口无鉴权，是便于本地联调的最小实现，服务只监听 `127.0.0.1`。
> 若部署到其他主机，需要由 A 增加内网鉴权/来源限制。

## 配置项（环境变量）

| 变量 | 默认值 | 说明 |
|---|---|---|
| `MOVIELENS_DIR` | `<repo>/data/ml-100k` | MovieLens 数据目录 |
| `ALGORITHM_MODEL_DIR` | `<repo>/algorithm/models` | 模型产物目录 |
| `ALGORITHM_RUNTIME_DIR` | `<repo>/algorithm/runtime` | 运行时目录 |
| `ALGORITHM_PROFILE_DB` | `<runtime>/profiles.sqlite3` | 在线用户资料 SQLite 路径 |
| `ALGORITHM_REPORT_DIR` | `<repo>/algorithm/reports` | 对比表输出目录 |
| `ALGORITHM_SEED` | `20270101` | 随机种子（SVD 初始向量等） |
| `ALGORITHM_SVD_FACTORS` | `100` | SVD 隐因子数 |
| `ALGORITHM_DEFAULT_ALGO` | `SVD` | 已评分用户默认使用的算法：`SVD` 或 `ItemCF` |

所有数据、模型产物、运行时数据库、报告默认都写到仓库所在盘（本项目为 D 盘），
不会写入系统盘的 Python 安装目录。若系统盘空间紧张，安装依赖时可加
`--no-cache-dir`，或把 `PIP_CACHE_DIR`、`TEMP` 指向 D 盘目录。

## 测试

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

测试覆盖：模型排序/排除已评分/确定性、留一法划分、指标公式、推荐字段结构、Top-10 排序、
未知用户热门兜底、偏好冷启动、评分后推荐变化、全量/增量同步幂等、SQLite 持久化、
非法参数校验与 ItemCF 服务路径。当前结果：**18 passed**。

## 已知限制

- NCF（可选）未实现；模型对比表为 MostPopular、ItemCF、SVD。
- 在线用户不重新训练全局模型，SVD/ItemCF 用其评分做折叠/画像；样本极少时个性化有限，
  这是为避免演示时重训的工程取舍。
- ItemCF 把 3～5 星视为正向兴趣；只给 1～2 星时 ItemCF 无正向画像，会走偏好/热门兜底。
- 模型与评估使用同一留一法协议选超参数（ItemCF top-K、SVD 因子数），未单独划验证集；
  作为课程项目可以接受，严格实验应在验证集上调参后只在测试集报告一次。
- 推荐理由是基于相似度/类型/热度的规则式解释，不是严格的因果归因。
