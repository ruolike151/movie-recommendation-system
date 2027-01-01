# 算法方案素材（给成员 A 写系统设计报告 / 对接使用）

> 编写：成员 B（算法）　日期：2027-01-01
>
> 配套：接口文档 v1.0、`algorithm/` 实现、`algorithm/reports/` 报告
>
> 本文档可直接摘录进系统设计报告的“算法方案”“接口设计”“部署与运行”章节。

## 1. 算法在系统中的位置

```
C 前端  →  A 后端（8080，/api/...）  →  B 算法服务（8000，/recommend）
                    │                           ↑
                    └── 评分/偏好变化后调用内部同步接口 ┘
```

- A 后端只调用 B 的 `GET /recommend?userId=<id>&size=<n>`；C 不直接调用 B。
- A 调用 B 的超时时间为 **2 秒**；超时、连接失败、非 200、返回不合法或空结果时，A 用热门推荐兜底（HTTP 200，`algo=MostPopular`，理由非空）。
- B 服务只监听 `127.0.0.1:8000`（本地演示）。A 负责对 C 暴露统一 `/api/recommendations`，由 token 确定用户身份。
- B 默认对已有评分的用户使用 **SVD**，可用环境变量 `ALGORITHM_DEFAULT_ALGO=ItemCF` 切换为 ItemCF；新用户无评分按 `Preference` / `MostPopular` 冷启动。

## 2. 数据与口径

### 2.1 数据读取与清洗（`algorithm/data.py`）

- 评分文件 `u.data`：`userId \t itemId \t rating \t timestamp`；
- 电影文件 `u.item`：竖线分隔；`title` 取英文原片名；类型取 19 列中去掉 `unknown` 后的 18 个英文原值；
- 清洗规则：
  1. 丢弃 `userId < 1`、电影不在 `u.item`、评分不是 1～5 整数的记录；
  2. 同一 `(userId, itemId)` 有多条时按 `timestamp` 保留最新一条；
  3. 统计结果随训练输出：原始 100000 条，清洗后 100000 条，非法 0 条，重复 0 条。
- 实际统计：943 位用户、1682 部电影、100000 条评分，评分均值 3.5299，稀疏度约 6.30%；每位用户评分 20～737 条（均值 106.04），每部电影被评分 1～583 次（均值 59.45）。评分分布：1 星 6110、2 星 11370、3 星 27145、4 星 34174、5 星 21201。

### 2.2 ID、标题、类型约定（与接口文档 v1.0 一致）

| 项 | 约定 |
|---|---|
| MovieLens 用户 | `userId` 1～943，仅用于数据集、训练与统计，不作为可登录账号 |
| 注册用户 | `userId >= 1000`，由 A 分配；B 对其读取 A 同步的资料 |
| 电影 | `itemId` 1～1682，与 `u.item` 一致 |
| `title` | MovieLens 英文原片名（如 `The Shawshank Redemption` / `Star Wars (1977)`），B 返回、A 转发、C 展示全链路一致；C 如需中文片名只能做展示层映射 |
| `genres` / `preferredGenres` | 18 个英文原值：`Action, Adventure, Animation, Children's, Comedy, Crime, Documentary, Drama, Fantasy, Film-Noir, Horror, Musical, Mystery, Romance, Sci-Fi, Thriller, War, Western`；不允许 `unknown` |
| 评分 | 1～5 的整数；重复提交覆盖，B 资料库同一用户同一电影只保留一条 |
| `score` | B 排序分归一化到 0～1，越大越相关，按降序返回 |

## 3. 推荐算法方案

### 3.1 总体路由（`algorithm/recommender.py`）

```
输入 userId、size（1～50，默认 10）
  ├─ userId 在 1～n_users（MovieLens）→ 取其历史评分
  ├─ userId >= 1000 → 读取 B 资料库中 A 同步的 preferredGenres 与 ratings
  ├─ 有评分 → 默认 SVD（或环境变量指定的 ItemCF），排除已评分电影
  ├─ 无评分但有偏好 → Preference：类型匹配电影按热度排序
  └─ 无评分无偏好 / 无匹配 → MostPopular
```

所有路径最后做分数归一化（在返回的 Top-N 内 min-max 到 0～1，第一名 1.0，保持降序），理由统一由 `algorithm/reasons.py` 生成。

### 3.2 MostPopular（热门兜底与基线）

- 训练：统计每部电影在全量训练评分中的评分人数；
- 推荐：按评分人数降序（并列按 `itemId` 升序），排除已评分电影；
- 用途：不个性化基线；新用户无偏好兜底；B 异常时由 A 兜底；
- 理由：`热门{类型中文}片，已有 {count} 人评分`（无类型时 `热门之选，已有 {count} 人评分`）。

### 3.3 ItemCF（基于物品的协同过滤）

- 训练矩阵 `R`：用户 × 物品的原始评分矩阵（未评分位置为 0）；
- 物品相似度：余弦相似度 `sim(i, j) = (r_i · r_j) / (||r_i|| ||r_j||)`；去对角、截断到 [0, 1]；
- 邻居裁剪：每个物品只保留相似度最高的 **top-50** 邻居并对称化（`max(top, top^T)`），降低长尾噪声；
- 用户画像：把评分 **>= 3** 的电影视为正向兴趣，组成 0/1 向量 `p_u`；预测分 `score(u, i) = sim(i, ·) · p_u`；
- 线上新评分无需重训：直接把新评分加入 `p_u` 重新计算；已评分的电影在返回前排除；
- 理由：取与目标电影最相似且用户评分 >= 3 的已评电影作为依据，输出“因为你喜欢《X》”（4～5 星）或“根据你对《X》的评分”（3 星）；
- 边界：用户只评过 1～2 星时无正向画像，B 层返回空并转偏好/热门兜底。

**选型说明**：最初尝试“去用户均值的修正余弦”，在留一法评估中命中 33/943，低于热门基线 47/943；原因是把未评分位置当作用户均值参与中心化，产生偏差。改为上述原始评分余弦 + top-50 邻居 + 正向评分画像后命中提升到 71/943，因此采用最终方案。该过程可在报告中作为“实验对比与调优”的素材。

### 3.4 SVD（PureSVD 矩阵分解）

- 训练矩阵：原始评分稀疏矩阵 `R`（未评分位置记 0，不做用户均值中心化）；
- 分解：对 `R` 做截断 SVD：`R ≈ U Σ V^T`，隐因子数 **k = 100**；实现用 `scipy.sparse.linalg.svds`，固定初始向量 `v0`（由随机种子 20270101 生成）保证确定性；
- 线上折叠（fold-in）：对用户已有评分向量 `r_u`（仅已评位置有值），预测排序分 `scores = V^T (V r_u)`（等价于把新用户投影到物品隐因子空间），无需重新训练；
- 推荐：排除已评分电影后按 `scores` 降序取 Top-N，再归一化到 0～1；
- 理由：找与目标电影有共同类型、且用户评分最高的已评电影作为依据，输出“因为你喜欢《X》，推荐同类{类型}片”；无共同类型时输出“因为你喜欢《X》，为你推荐这部影片”（3 星及以下改为“根据/参考你对《X》的评分”）；
- 冷启动边界：无评分不进入 SVD；只有 1 条评分也能折叠出个性化排序。

**选型说明**：同样先试过“去用户均值后再 SVD”，命中 27/943，低于热门；改为纯原始矩阵 SVD（k=100）后命中 82/943，成为最优模型。k 的对比（本协议上）：k=20 命中 78、k=50 命中 78、k=64 命中 77、k=80 命中 76、k=100 命中 82、k=128 命中 81、k=160 命中 83；取 k=100 在效果与模型体积之间较平衡。需说明：这些超参数是在同一留一法协议上比较选择的，作为课程项目简化，严格做法应另划验证集调参。

### 3.5 Preference（按注册偏好冷启动）

- 候选：`genres` 与 `preferredGenres` 有交集的全部电影；
- 排序：按全局评分人数降序（并列按 `itemId` 升序），取前 `size`；
- `algo = "Preference"`；理由：`符合你选择的偏好类型：{匹配类型中文}`；
- 无偏好或没有匹配 → 转 MostPopular；用户一旦有评分则不再走 Preference。

### 3.6 推荐理由规则汇总

| `algo` | 依据 | 生成文本示例 |
|---|---|---|
| `SVD` | 与目标电影共享类型、用户评分最高的已评电影 | 因为你喜欢《Star Wars (1977)》，推荐同类冒险片 |
| `ItemCF` | 与目标电影最相似、用户评分 >= 3 的已评电影 | 因为你喜欢《Forrest Gump (1994)》 |
| `Preference` | 目标电影命中的注册偏好类型 | 符合你选择的偏好类型：科幻、动作 |
| `MostPopular` | 目标电影首个类型与评分人数 | 热门剧情片，已有 300 人评分 |

所有理由均为非空中文文本；A 兜底路径由 A 生成热门理由。

## 4. 离线评估方案与结果

### 4.1 评估协议

- 数据：MovieLens 100K 全量；每位用户按 `timestamp` 留出最后 1 条评分作测试集，其余训练；
- 训练集 99057 条、测试集 943 条、评估用户 943 位；
- 候选：训练集中用户未评分的全部电影（1682 部全目录排序，不采样负例）；
- `Precision@10 = 命中数 / (10 × 用户数)`；`Recall@10 = 命中数 / (1 × 用户数)`（每位用户仅 1 条留出，故等于 Top-10 命中率）；
- 随机种子 20270101；SVD 因子数 100；ItemCF top-K 50；
- 复现命令：`.\.venv\Scripts\python.exe -m algorithm.train`；重复运行模型参数逐字节一致、指标一致。

### 4.2 最终对比表（真实数值，供系统设计报告与看板）

| 算法 | Precision@10 | Recall@10 | 命中次数 / 评估用户数 | 推荐覆盖率@10 |
|---|---:|---:|---:|---:|
| MostPopular（基线） | 0.004984 | 0.049841 | 47 / 943 | 0.0541 |
| ItemCF | 0.007529 | 0.075292 | 71 / 943 | 0.1837 |
| SVD（PureSVD，k=100） | 0.008696 | 0.086957 | 82 / 943 | 0.3918 |

- NCF 为交接文档明确的选做项，本次未实现，表中与看板指标 JSON 均不含 NCF；
- 指标数值偏低是 MovieLens 稀疏 + 全目录排序 + 单样本留一法的正常结果，报告已解释；**不得修改或伪造**；
- 给 A 看板接口 `GET /api/dashboard/model-metrics` 用的最终 JSON：`algorithm/reports/model_metrics.json`：

```json
{
  "metrics": [
    {"algo": "ItemCF", "precisionAt10": 0.007529, "recallAt10": 0.075292},
    {"algo": "SVD", "precisionAt10": 0.008696, "recallAt10": 0.086957}
  ]
}
```

（JSON 文件还带 `generatedAt` 字段，A 配置接口时可忽略或保留。）

### 4.3 可摘录的结论

1. 在相同协议与候选集下，ItemCF、SVD 均优于不个性化热门基线，命中数分别为 71、82 对 47；
2. SVD 比 ItemCF 多命中 11 位用户，且推荐覆盖率更高（39.2% 对 18.4%），说明隐因子模型能覆盖更多长尾电影；
3. 对稀疏显式评分，先做去均值中心化反而损害本数据集上的 Top-N 排序；原始矩阵余弦与 PureSVD 更适合作为本项目最终方案；
4. 线上服务默认使用效果最好的 SVD，同时保留 ItemCF 便于解释与对照实验。

## 5. B 服务接口清单（A 对接用）

### 5.1 对外接口

**`GET /recommend?userId=<用户ID>&size=<条数>`**

| 参数 | 必填 | 说明 |
|---|---|---|
| `userId` | 是 | 正整数；1～943 为 MovieLens 用户，>=1000 为注册用户 |
| `size` | 否 | 默认 10，范围 1～50 |

成功响应（HTTP 200）：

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

（以上数值为实测样例。）

- 每项仅四个字段；`score` 降序、0～1；无重复；`reason` 非空；排除该用户已评分电影；
- `algo` ∈ `{SVD, ItemCF, Preference, MostPopular}`（NCF 未实现）；
- 参数非法返回 HTTP 400，A 可将非 200 视为异常并走兜底。

**`GET /health`** → `{"status": "UP"}`。

### 5.2 内部同步接口（本次由 B 新增，供 A 调用）

> 接口文档 5.2 将“A 如何让 B 获得当前用户最新评分与偏好”留给 A、B 具体确定。B 建议采用以下 HTTP 同步方案，并已实现、测试通过；如 A 更倾向共享数据库等方案，可在接口会确认后替换，只需保持 `/recommend` 不变。

| 方法与路径 | 请求体 | 响应（200） | 说明 |
|---|---|---|---|
| `PUT /internal/users/{userId}/profile` | `{"preferredGenres": ["Sci-Fi"], "ratings": [{"itemId": 318, "rating": 5}]}` | `{"userId": 1001, "preferredGenres": [...], "ratingCount": n}` | 全量替换，适合首次配置、B 资料丢失后对账、启动重推 |
| `PUT /internal/users/{userId}/ratings/{itemId}` | `{"rating": 5}` | `{"userId": 1001, "itemId": 318, "rating": 5}` | 单条写入/覆盖，幂等；评分变化后调用 |
| `PUT /internal/users/{userId}/preferences` | `{"preferredGenres": ["Action", "Comedy"]}` | `{"userId": 1001, "preferredGenres": [...]}` | 替换偏好类型 |
| `GET /internal/users/{userId}/profile` | — | `{"userId": ..., "preferredGenres": [...], "ratings": [{"itemId": ..., "rating": ...}]}` | 调试/对账；未同步返回 404 |

校验：只接受 `userId >= 1000`（拒绝覆盖 1～943）；类型必须是 18 个英文原值；`itemId` 必须存在；`rating` 为 1～5 整数；全量 `ratings` 中 `itemId` 不能重复。校验失败返回 400。

### 5.3 推荐给 A 的调用顺序（保证“下一次推荐体现新评分”）

1. 用户提交/修改评分：A 写自己的数据库并提交；
2. A 调用 `PUT /internal/users/{userId}/ratings/{itemId}`（或 `profile`）同步到 B，成功后向 C 返回评分成功；
3. C 重新请求 A 的 `/api/recommendations`；A 调 B 的 `/recommend`（带当前 userId、size=10），B 读取最新资料并排除已评分电影；
4. 若 B 调用失败/超时（2 秒），A 用自己的热门数据兜底返回 200 + `MostPopular` + 非空理由；
5. B 恢复后，A 可重试失败的同步；若担心资料不一致，对活跃用户或全部注册用户重推一次全量 `profile` 对账。

说明：B 将同步资料持久化在 `algorithm/runtime/profiles.sqlite3`（不入库），B 重启后资料仍在，不必每次启动都全量重推；但 A 的数据库始终是权威来源，B 丢失资料时以 A 的全量重推为准。注册用户偏好变化（如果未来允许修改）同理调用 `preferences`。

### 5.4 推荐的 C 侧展示口径（提醒 C）

- C 只依赖 `itemId/title/score/reason` 四个字段与顶层 `algo`；
- `score` 可显示为“匹配度/推荐分”；`algo` 只作展示或调试，不写死枚举分支；
- 类型在接口中为英文，C 负责映射中文；
- 正常与降级路径都尽量有可展示列表；列表为空展示空状态；不要针对“B 服务异常”单独做错误页。

## 6. 部署与运行

### 6.1 环境与依赖

- Python 3.10.11（本项目实测），依赖见 `algorithm/requirements.txt`：numpy、scipy、fastapi、uvicorn[standard]、httpx、pytest、certifi；
- 仅用 CPU：ItemCF 为 943×1682 稠密矩阵运算，SVD 用 scipy ARPACK 求解 100 个奇异向量；本机训练与评估在秒级到十几秒级可完成；
- 不需要 GPU、数据库服务或 Java；依赖安装在项目内 `.venv/`，不修改系统 Python 与 C 盘路径（模型、数据、运行时文件均在仓库磁盘内）。

### 6.2 启动步骤（仓库根目录）

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r algorithm\requirements.txt
.\.venv\Scripts\python.exe algorithm\scripts\download_data.py
.\.venv\Scripts\python.exe -m algorithm.train
.\.venv\Scripts\python.exe -m uvicorn algorithm.service:app --host 127.0.0.1 --port 8000
```

健康检查：`http://127.0.0.1:8000/health`。服务启动需读取 `data/ml-100k` 与 `algorithm/models/` 产物；产物不入库，新环境需先执行 `python -m algorithm.train`（约几秒至十几秒）。

### 6.3 配置项

| 变量 | 默认 | 说明 |
|---|---|---|
| `MOVIELENS_DIR` | `<repo>/data/ml-100k` | 数据集目录 |
| `ALGORITHM_MODEL_DIR` | `<repo>/algorithm/models` | 训练产物（`recommender_bundle.npz`、`training_metadata.json`） |
| `ALGORITHM_RUNTIME_DIR` / `ALGORITHM_PROFILE_DB` | `<repo>/algorithm/runtime` / 其下 `profiles.sqlite3` | 在线用户资料库 |
| `ALGORITHM_REPORT_DIR` | `<repo>/algorithm/reports` | 对比表输出 |
| `ALGORITHM_SEED` | `20270101` | 随机种子 |
| `ALGORITHM_SVD_FACTORS` | `100` | 隐因子数 |
| `ALGORITHM_DEFAULT_ALGO` | `SVD` | 已评分用户使用的算法（`SVD` / `ItemCF`） |

### 6.4 训练产物与入库边界

- 入库：代码、测试、`algorithm/reports/*`（对比表/指标 JSON/CSV）、文档；
- 不入库（`.gitignore` 已覆盖）：`data/`、`algorithm/models/`、`algorithm/runtime/`、`*.npz`、`*.sqlite3` 等；
- 新环境复现：安装依赖 → 下载数据 → `python -m algorithm.train`，即可得到完全一致的模型与指标。

### 6.5 测试情况

`python -m pytest -q`：18 passed。覆盖模型/评估（5 项）与服务集成（13 项）：推荐字段与排序、排除已评分、参数校验、无资料用户热门兜底、偏好冷启动与偏好更新、评分同步后推荐变化、全量替换/增量覆盖/幂等、SQLite 持久化、同步校验错误、ItemCF 服务路径。

## 7. B 侧对照接口文档 5.5 验收项的状态

| 验收场景 | B 侧状态 | 说明 |
|---|---|---|
| 老用户评分后下一次推荐体现变化、已评分不出现 | 已实现并本地实测（B 侧） | 需 A 联调验证：A 评分后调用同步接口 + 再调 `/recommend` |
| 新用户有偏好、无评分 → `Preference` | 已通过测试 | `PUT profile` 后 GET 推荐 |
| 新用户无偏好 → `MostPopular` | 已通过测试 | 空偏好/空评分资料 |
| B 服务停掉或超时 → A 返回 `MostPopular` 兜底 | B 侧无法单独完成 | 由 A 实现并演练，接口文档 3.10/5.2 已约定 |
| `items` 字段齐全、`reason` 非空、无重复、`score` 降序 | 已通过测试与实测 | — |
| 返回条数不超过 `size`，`size=10` 验证 Top-10 | 已通过测试 | size 范围 1～50 |

## 8. 已知限制与后续可扩展

1. NCF（可选）未实现，看板模型对比只有 ItemCF、SVD 两条（加 MostPopular 作为基线仅在完整对比表）；
2. 在线用户不重训全局模型：SVD 用折叠、ItemCF 用画像；样本极少时个性化信号弱，靠偏好/热门兜底；
3. 评估为单样本留一法，指标方差较大；后续可做 5 折交叉验证、多留出样本或按评分 >=4 过滤相关项；
4. 超参数在同一测试协议上对比选择，严格实验应划验证集；
5. 推荐理由为规则式解释，不是严格因果归因；可扩展基于邻居贡献的细粒度解释；
6. 内部同步接口当前无鉴权，仅监听本机；部署到非本机需 A 增加鉴权/网络限制；
7. 可扩展方向：用户偏好修改界面、基于内容的冷启动、增量/定时重训、A/B 实验、NCF（PyTorch）。

## 9. 文件索引

| 文件 | 内容 |
|---|---|
| `algorithm/README.md` | 启动、接口、配置、测试说明 |
| `docs/需求分析报告.md` | B 主笔的需求分析报告 |
| `algorithm/reports/model_comparison.md` | 模型效果对比表（可进报告/看板） |
| `algorithm/reports/model_metrics.json` | 给 A 看板接口的指标 JSON |
| `algorithm/models/training_metadata.json` | 训练元数据（本地生成，不入库） |
| `algorithm/service.py` | FastAPI 应用 |
| `algorithm/recommender.py` | 推荐编排与同步校验 |
| `algorithm/tests/` | 自动化测试 |
