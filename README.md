# local-first-agent

**个人 AI 自动化工作台** · Local-first 的 Agent 基础设施

> 调度 / 工具 / 记忆 / 数据 四层架构；数据留在本机，模型只负责计算。

## 架构

| 层 | 内容 |
|---|---|
| 调度层 | 定时任务 / 工作流 |
| 工具层 | MCP 桌面控制 / 浏览器自动化 / 搜索 |
| 记忆层 | 分层记忆 + 完整性校验 |
| 数据层 | SQLite |

## 特性

- **上下文工程流水线**：压缩前检查 → 摘要 → 归档索引
- **会话归档**：结构化归档 73 条历史会话，整理为 6 篇主题文档
- **`fact_guard.py`**：多文件备份、章节级完整性校验、桌面同步与滚动清理
- **成本估算**：基于 token 用量估算调用成本，定时与云端 API 对照并分析误差来源

## 代码

| 文件 | 说明 |
|---|---|
| `scripts/fact_guard.py` | 记忆守护：`check` / `backup` / `verify` / `recover` / `desktop-sync` / `prune` |
| `scripts/config.example.json` | 配置示例（目录、文件清单、健康阈值、关键章节） |

```bash
cp scripts/config.example.json scripts/config.json   # 改成自己的路径
python scripts/fact_guard.py backup
python scripts/fact_guard.py check
```

## 技术栈

`Python` · `SQLite` · `MCP` · `Shell` · `DeepSeek / Claude / GPT`

## 设计原则

- 本地优先：数据留在本机，模型只负责计算
- 改前备份，改后校验
