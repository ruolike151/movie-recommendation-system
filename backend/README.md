# 后端服务（FastAPI + SQLite）

成员 A 负责。接口契约以仓库根目录的 [接口文档 v1.1](../接口文档-v1.1.md) 为准。

## 环境与依赖

- Python 3.12
- FastAPI 0.170.9、Uvicorn 0.58.0、httpx 0.29.0
- SQLite（Python 标准库）
- 开发依赖：pytest 9.2.0

在 `backend/` 目录下准备环境（Windows）：

```powershell
cd backend
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
```

## 启动

在 `backend/` 目录下运行：

```powershell
.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8080
```

- 后端基础地址：`http://localhost:8080`
- 交互式接口文档（开发调试用）：`http://localhost:8080/docs`
- 健康检查：`GET http://localhost:8080/api/health`
- 首次启动会自动创建 SQLite 数据库：`backend/data/app.db`（已在 `.gitignore` 中忽略）
- 默认允许跨域的前端地址：`http://localhost:5173`

## 环境变量（可选）

不设置时使用以下默认值，本地开发可以直接启动。

| 变量 | 默认值 | 说明 |
|---|---|---|
| `APP_DB_PATH` | `backend/data/app.db` | SQLite 数据库文件路径 |
| `APP_SECRET_KEY` | `dev-only-change-me` | 登录 token 签名密钥；部署或公开演示前请改成随机值 |
| `APP_TOKEN_TTL_SECONDS` | `86400` | token 有效期（秒） |
| `APP_CORS_ORIGINS` | `http://localhost:5173` | 允许跨域的前端地址，多个用逗号分隔 |
| `ALGO_SERVICE_URL` | `http://localhost:8000` | B 的算法服务地址 |
| `ALGO_TIMEOUT_SECONDS` | `2` | 调用 B 的超时秒数 |

PowerShell 设置示例：`$env:APP_SECRET_KEY = "替换为随机字符串"`，再启动服务。

## 导入数据

### 1. MovieLens 100K

在 `backend/` 目录下执行（`--ml-dir` 指向解压后的 `ml-100k` 目录，里面有 `u.item` 和 `u.data`）：

```powershell
.venv\Scripts\python.exe -m scripts.import_movielens --ml-dir "你的路径\ml-100k"
```

- 导入 1682 部电影、约 100000 条评分；数据集用户以 `dataset_<id>` 占位，不能登录。
- 在线注册用户 ID 仍从 1000 开始。
- 脚本可重复执行，会更新已有记录，不会重复插入。

### 2. 模型效果指标（B 提供后导入）

JSON 文件格式与接口返回结构一致：

```json
{
  "metrics": [
    { "algo": "ItemCF", "precisionAt10": 0.095, "recallAt10": 0.048 },
    { "algo": "SVD", "precisionAt10": 0.105, "recallAt10": 0.056 }
  ]
}
```

在 `backend/` 目录下执行：

```powershell
.venv\Scripts\python.exe -m scripts.import_metrics --file "你的路径\model_metrics.json"
```

> 未导入指标时，`GET /api/dashboard/model-metrics` 会返回 500 `INTERNAL_ERROR`，这是接口文档规定的行为；需要 B 的最终对比表数据。

## 测试

在 `backend/` 目录下运行：

```powershell
.venv\Scripts\python.exe -m pytest tests -q
```

测试覆盖：认证与错误格式、电影列表/详情、评分、收藏、推荐成功/兜底/非法响应、看板统计、MovieLens 导入、模型指标导入、A/B 资料同步、SQLite 内存临时存储。当前结果：**70 passed**。

## 第一版已实现接口

- `POST /api/auth/register`
- `POST /api/auth/login`
- `GET /api/auth/me`
- `GET /api/movies`
- `GET /api/movies/{itemId}`
- `PUT /api/movies/{itemId}/rating`
- `PUT /api/movies/{itemId}/favorite`
- `DELETE /api/movies/{itemId}/favorite`
- `GET /api/me/favorites`
- `GET /api/recommendations`
- `GET /api/dashboard/rating-distribution`
- `GET /api/dashboard/genre-popularity`
- `GET /api/dashboard/model-metrics`
- `GET /api/health`

## 数据库表

| 表 | 内容 |
|---|---|
| `users` | 用户、用户名（唯一、小写）、密码哈希、偏好类型；在线用户 ID 从 1000 起 |
| `movies` | itemId、英文标题、类型 JSON、上映日期 |
| `ratings` | 用户-电影唯一评分，1～5；重复评分覆盖 |
| `favorites` | 用户-电影收藏及收藏时间 |
| `model_metrics` | 模型指标（algo、Precision@10、Recall@10） |

## 推荐接口与 B 的对接状态

- 已接入 B 的内部同步接口（详见 `algorithm/README.md`）：
  - 注册成功 → `PUT http://localhost:8000/internal/users/{userId}/profile`，发送偏好类型与空评分列表；
  - 评分成功 → `PUT http://localhost:8000/internal/users/{userId}/ratings/{itemId}`，发送最新评分；
  - 每次请求推荐前 → 先用 A 数据库中的最新资料全量调用一次 profile 同步，再请求推荐，保证 B 使用最新评分与偏好。
- 同步超时使用 `ALGO_TIMEOUT_SECONDS`（默认 2 秒）。注册/评分时的同步失败不会影响本地写入并返回成功；推荐前的 profile 同步失败时直接走热门兜底，不调用 `/recommend`。
- 推荐请求调用 B 在 `http://localhost:8000` 的 `GET /recommend?userId=<用户ID>&size=<条数>`。
- 校验 B 返回的 `algo`、`items` 和四个字段；过滤已评分电影、不存在于本地数据库的电影、重复项，并用本地电影标题覆盖 B 返回的标题。
- B 不可用、超时、返回非法结构或过滤后为空时，使用热门推荐兜底：`algo=MostPopular`，理由为“当前热门，供你参考”，返回 0～1 的排序分。
- 算法服务启动、内部同步接口字段与模型产物说明见 [algorithm/README.md](../algorithm/README.md)。
- 本机已使用 B 的清洗数据（`ml-100k-clean`，本地不入库）训练并启动 B 服务，真实联调通过：注册同步 profile、评分同步单条 rating、`Preference → SVD` 推荐变化、排除已评分、收藏、看板与 `MostPopular` 兜底。
