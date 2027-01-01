# 个性化电影推荐系统

人工智能综合课程设计项目，三人小组完成。基于 **MovieLens 100K** 数据集，构建可演示的电影推荐网站：用户注册登录、浏览电影、打 1–5 星、收藏；系统给出 Top 10 个性化推荐及中文推荐理由，并提供评分分布、类型热度、模型效果对比三类数据看板。

## 项目文档

| 文档 | 说明 |
|---|---|
| [项目总体思路与分工](个性化推荐系统-项目总体思路与分工.md) | 原始目标、三人协作前约定与分工 |
| [接口文档 v1.1](接口文档-v1.1.md) | 对外业务接口与 A/B 内部同步接口约定 |
| [系统设计报告](docs/系统设计报告.md) | 架构、模块、数据库、算法、接口与部署设计（当前 v0.2） |
| [需求分析报告](docs/需求分析报告.md) | 功能/非功能需求、智能化需求与冷启动（成员 B） |
| [项目总结报告](frontend/docs/项目总结报告.md) | 完成度、分工、问题与结论（成员 C） |
| [演示脚本](frontend/docs/演示脚本.md) | 约 5 分钟演示流程与讲解稿（成员 C） |
| [成员 C 真实三端验收记录](frontend/docs/阶段交接.md) | 11 项真实接口验收场景与截图索引 |
| [最终验收记录](docs/最终验收记录.md) | 组长 A 的最终测试、联调复核与验收结论 |

> 正式演示视频约 5 分钟，**单独交付，不在 GitHub 仓库中**；仓库内保留演示脚本、项目总结和验收截图（`frontend/docs/screens/`）。

## 远程仓库

- 仓库网页：<https://github.com/ruolike151/movie-recommendation-system>
- HTTPS 克隆地址：`https://github.com/ruolike151/movie-recommendation-system.git`
- 当前可见性：Public；默认分支：`main`
- 协作者：成员 B（`ikunkun208`）、成员 C（`Qingjing520`）已加入协作者

## 角色分工

| 角色 | 负责内容 |
|---|---|
| 成员 A（组长 / 后端） | 接口设计、数据库、后端服务、对接算法服务、三端集成、系统设计报告 |
| 成员 B（算法） | 数据处理、模型训练与评估、算法服务、模型效果对比表、需求分析报告 |
| 成员 C（前端 + 视频） | 前端页面、打分与看板交互、演示视频、项目总结报告 |

## 仓库结构

| 目录 | 说明 |
|---|---|
| `backend/` | FastAPI + SQLite 后端、数据库导入脚本、测试（成员 A） |
| `algorithm/` | 数据读取、MostPopular/ItemCF/SVD、评估、FastAPI 算法服务（成员 B） |
| `frontend/` | Vue 3 + Vite 前端、看板、演示材料（成员 C） |
| `docs/` | 需求分析报告、系统设计报告、最终验收记录等共享文档 |

## 项目状态

- PR #2～#8 均已合并；验收代码基线为 `main` @ `dc7df18`。
- 4 个功能全部可演示：用户与打分（含收藏）、个性化 Top 10 推荐、推荐理由、数据看板。
- **A+B 真实联调通过**：清洗数据导入 SQLite，注册同步偏好、评分同步、`Preference → SVD`、已评分排除、看板统计、停 B 后 `MostPopular` 兜底。
- **C 真实三端联调通过（11/11）**：使用独立后端/算法副本、独立测试库与新账号，通过真实浏览器完成；逐项记录与截图见 [阶段交接.md](frontend/docs/阶段交接.md)。
- A 在最终代码上复跑：后端 **70 passed**、算法 **18 passed**、前端 UI/API client 检查通过、生产构建成功；并复核 C 的验收记录与截图。详见 [最终验收记录](docs/最终验收记录.md)。
- NCF 为选做项，本次未实现；模型指标只包含 ItemCF、SVD 的真实评估结果。
- 清洗数据、模型产物、运行时 SQLite 数据库、个人交接文档与演示视频均不入库。

## 快速开始（全栈）

需要同一台电脑上运行三端（默认地址均为本机；启动顺序：B → A → C）。

### 0. 准备数据与工具

- Python 3.10+（本机验证 Python 3.12.9）与 Node.js 22.12+（本机验证 v22.23.2）
- 清洗数据 `ml-100k-clean`（来自成员 B，**不在仓库中**）：包含 `u.item`、`u.data`、`movies.csv`、`ratings.csv` 等
- 模型产物由训练生成（`algorithm/models/recommender_bundle.npz`、`training_metadata.json`，不入库）

### 1. 启动 B 算法服务（8000）

在仓库根目录执行（路径替换为你的清洗数据目录）：

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r algorithm\requirements.txt

$env:MOVIELENS_DIR = "你的路径\ml-100k-clean"
# 只有模型产物不存在时才需要重新训练（会生成模型产物与对比表）
.\.venv\Scripts\python.exe -m algorithm.train

.\.venv\Scripts\python.exe -m uvicorn algorithm.service:app --host 127.0.0.1 --port 8000
```

健康检查：`http://127.0.0.1:8000/health`

### 2. 启动 A 后端（8080）

```powershell
cd backend
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements-dev.txt

# 只有数据库不存在/需要重建数据时才需要导入
.venv\Scripts\python.exe -m scripts.import_movielens --ml-dir "你的路径\ml-100k-clean"
.venv\Scripts\python.exe -m scripts.import_metrics --file "..\algorithm\reports\model_metrics.json"

.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8080
```

健康检查：`http://127.0.0.1:8080/api/health`；调试文档：`http://127.0.0.1:8080/docs`

### 3. 启动 C 前端（5173）

```powershell
cd frontend
npm ci
npm run dev
```

访问：`http://localhost:5173`（Vite 会把 `/api/` 代理到 `http://localhost:8080`；`npm run demo` 是示例数据模式，真实联调请用 `npm run dev`）。

各端更详细的依赖、配置和测试命令见 [backend/README.md](backend/README.md)、[algorithm/README.md](algorithm/README.md)、[frontend/README.md](frontend/README.md)。

## 测试

在对应目录执行（详见各端 README）：

```powershell
# A 后端：backend 目录
.venv\Scripts\python.exe -m pytest tests -q

# B 算法：仓库根目录（需要清洗数据与模型产物）
.\.venv\Scripts\python.exe -m pytest algorithm/tests -q

# C 前端：frontend 目录
npm test
npm run build
```

## Git 分支约定

| 分支 | 用途 |
|---|---|
| `main` | 验收基线，保持可运行 |
| `feature/backend` | 成员 A：后端、数据库、接口 |
| `feature/algorithm` | 成员 B：数据处理、模型、算法服务 |
| `feature/frontend` | 成员 C：前端、看板、演示视频 |

- 功能在个人分支开发，通过 PR 合入 `main`；合并前由另一位组员查看。
- 提交信息写清楚改了什么。
- `data/`、`ml-100k-clean/`、模型产物、SQLite 数据库与视频不入库。

## 技术栈

- 后端：FastAPI + SQLite（成员 A）
- 前端：Vue 3 + Vite（成员 C）
- 算法：Python + NumPy/SciPy（MostPopular、ItemCF、SVD；成员 B）
- 模型服务：FastAPI + Uvicorn，`127.0.0.1:8000`（成员 B）
- NCF：本次未实现（选做项）
