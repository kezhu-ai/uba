"""UBA Memory System

ChatGPT 设计:5 层认知中"大脑"层
  v0.1 (本文件): 骨架 - 只 record + basic recall,SQLite
  v0.2 (Qdrant): 加 embeddings + 语义检索
  v0.3 (完整): 跨 session 持久 + 自动压缩 + 隐私隔离

Memory 三种:
  - Short-term: 当前任务步骤(Redis-like,本机 SQLite)
  - Episodic: 任务 + 步骤 + 结果(本机 SQLite)
  - Semantic: 长期知识(Qdrant/Chroma,占位)

v0.2 加:
  - Site Playbooks(站点结构经验)
  - User Preferences(用户偏好)
"""

from uba.memory import store, episode, recall, playbooks, preferences

__all__ = ["store", "episode", "recall", "playbooks", "preferences"]