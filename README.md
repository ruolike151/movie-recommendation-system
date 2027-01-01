# 个性化电影推荐系统

人工智能综合课程设计项目，三人小组完成。基于 MovieLens 100K 数据集，构建可演示的电影推荐网站：用户浏览电影、打 1–5 星、收藏；系统给出 Top 10 个性化推荐及推荐理由；提供评分分布、类型热度、模型效果对比等数据看板。

## 项目文档

- [项目总体思路与分工](个性化推荐系统-项目总体思路与分工.md)
- [接口文档 v1.1](接口文档-v1.1.md)

## 远程仓库

- 仓库网页：<https://github.com/ruolike151/movie-recommendation-system>
- HTTPS 克隆地址：`https://github.com/ruolike151/movie-recommendation-system.git`
- 当前可见性：Public；默认分支：`main`
- 协作者：B、C 的 GitHub 账号待补充，由 A 在 Settings → Collaborators 中邀请。

## 角色分工

| 角色 | 负责内容 |
|---|---|
| 成员 A（组长 / 后端） | 接口设计、数据库、后端服务、对接算法服务、三端集成、系统设计报告 |
| 成员 B（算法） | 数据处理、推荐模型训练与评估、算法服务、模型效果对比表、需求分析报告 |
| 成员 C（前端 + 视频） | 前端页面、打分与看板交互、演示视频、项目总结报告 |

## 仓库结构（随开发补充）

| 目录 | 说明 |
|---|---|
| `backend/` | 后端服务（成员 A） |
| `algorithm/` | 数据处理、模型训练与算法服务（成员 B） |
| `frontend/` | 前端页面与看板（成员 C） |

> 后端启动见 [backend/README.md](backend/README.md)；算法服务见 [algorithm/README.md](algorithm/README.md)；前端见 [frontend/README.md](frontend/README.md)。

## 当前进度

- **后端（成员 A）**：已完成注册登录、电影列表/详情、评分、收藏、推荐（对接 B 算法服务 + 热门兜底）、看板、健康检查；已接入 B 的内部资料同步（注册 profile、评分 rating、推荐前 profile 对账）。后端 70 项测试通过。
- SQLite 数据库初始化、MovieLens 100K 导入脚本、模型指标导入脚本均已完成；已用 B 的清洗数据导入 1682 部电影、943 个数据集用户、100000 条评分和 ItemCF/SVD 真实指标。
- **算法（成员 B）**：数据清洗、MostPopular/ItemCF/SVD、留一法评估与对比表、FastAPI 推荐服务（含冷启动、推荐理由、内部同步）均已完成；B 的 18 项测试通过。NCF 本次未实现。
- **前端（成员 C）**：Vue 3 + Vite 前端第一版已合并到 `main`（PR #2），示例数据下功能测试通过；项目总结报告初稿、演示脚本和约 5 分钟演示视频已完成。
- A、B 已用真实清洗数据和真实模型完成联调：新用户偏好冷启动、评分同步、评分后推荐变化、收藏、看板指标和 B 停止后的热门兜底均通过。当前联调记录见 [backend/README.md](backend/README.md)；A 的新同步代码在 `feature/backend`，尚需 PR 合入 `main`。

## Git 分支约定

| 分支 | 用途 |
|---|---|
| `main` | 保持随时可运行，不直接在上面开发 |
| `feature/backend` | 成员 A：后端、数据库、接口 |
| `feature/algorithm` | 成员 B：数据处理、模型、算法服务 |
| `feature/frontend` | 成员 C：前端、看板、演示视频 |

- 每人从 `main` 拉取自己的分支，在各自分支上开发。
- 功能完成后合并回 `main`，合并前请另一位组员检查。
- 提交信息写清楚改了什么。
- `data/`、数据集与模型文件不入库。

## 技术栈

- 后端：FastAPI + SQLite（成员 A，已确定）
- 前端：Vue 3 + Vite（成员 C，已确定）
- 算法：Python + NumPy/SciPy（ItemCF、SVD；MostPopular 基线）
- 模型服务：FastAPI + Uvicorn，监听 `127.0.0.1:8000`（成员 B，已确定）
- NCF：本次未实现（选做项）
