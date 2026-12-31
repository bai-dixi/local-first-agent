# local-first-agent

**个人 AI 自动化工作台** · 本地优先（Local-first）的 Agent 基础设施

数据保存在本机，模型只负责计算。工作台将任务调度、工具调用、记忆管理与数据存储分为四层。

## 分层架构

| 层 | 内容 |
|---|---|
| 调度层 | 定时任务 / 工作流 |
| 工具层 | MCP 桌面控制 / 浏览器自动化 / 搜索 |
| 记忆层 | 分层记忆 + 完整性校验 |
| 数据层 | SQLite |

## 上下文管理与工程实践

- **上下文处理**：压缩前检查 → 生成摘要 → 建立归档索引。
- **会话归档**：已将 73 条历史会话结构化归档，整理为 6 篇主题文档。
- **记忆完整性**：修改前备份，修改后校验。`fact_guard.py` 支持多文件备份、章节级完整性校验、桌面同步与滚动清理。
- **调用成本估算**：根据 token 用量估算成本，定期与云端 API 数据对照，分析误差来源。

## 记忆管理脚本与配置

| 文件 | 说明 |
|---|---|
| `scripts/fact_guard.py` | 记忆守护：`check` / `backup` / `verify` / `recover` / `desktop-sync` / `prune` |
| `scripts/config.example.json` | 配置示例（目录、文件清单、健康阈值、关键章节） |

### 备份与检查

复制示例配置后，将其中的路径改为本机路径，再依次执行备份和检查。

```bash
cp scripts/config.example.json scripts/config.json   # 改成自己的路径
python scripts/fact_guard.py backup
python scripts/fact_guard.py check
```

## 技术栈

`Python` · `SQLite` · `MCP` · `Shell` · `DeepSeek / Claude / GPT`
