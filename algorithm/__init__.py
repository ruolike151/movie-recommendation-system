"""个性化电影推荐系统 · 任务 B（算法）实现。

模块划分：

- ``data``：MovieLens 100K 数据读取与清洗
- ``models``：MostPopular / ItemCF / SVD 三个推荐模型
- ``evaluation``：留一法离线评估（Precision@10 / Recall@10）
- ``train``：训练、评估并导出模型产物与模型效果对比表
- ``service``：FastAPI 推荐服务（供 A 的后端调用）
- ``recommender``：服务层的推荐编排（冷启动、推荐理由、在线用户数据）
- ``profiles``：A 同步过来的注册用户评分/偏好的持久化存储
"""

__version__ = "1.0.0"
