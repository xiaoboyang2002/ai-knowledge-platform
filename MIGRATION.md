# 迁移说明

## 原则

- 原仓库不删除、不改写历史，只打本地 tag `pre-integration`。
- 总仓当前采用“复制 tracked files”的方式迁移，保证代码可运行；完整 git 历史仍保留在原仓库。
- 后续如需把历史并入总仓，可用 `git subtree` 或临时克隆 + `git filter-repo`，不要直接覆盖本仓库已有提交。

## 来源

| 原仓库 | 迁入位置 | 来源 commit | 迁移方式 |
|---|---|---|---|
| `E:\A肖博洋工作文件\工作实习\实习项目\rag-agent-kb` | `services/rag` | `9a8e9ab` | `git archive HEAD` |
| `E:\A肖博洋工作文件\工作实习\实习项目\ai-chat-app` | `services/chat` | `87b677d` | `git archive HEAD:backend` |
| `E:\A肖博洋工作文件\工作实习\实习项目\ai-chat-app` | `web` | `87b677d` | `git archive HEAD:frontend` |
| `E:\A肖博洋工作文件\工作实习\实习项目\rbac-admin` | `services/admin` | `ec9858e` | `git archive HEAD` |

## 回滚

原仓库仍可直接运行：

```powershell
cd ..\rag-agent-kb
git status
git checkout pre-integration
```

总仓只新增目录，不修改原仓库文件。

## 未迁入的内容

- `.git/`、`.venv/`、`node_modules/`、本地 `data/`、运行日志、JMeter 原始结果、截图缓存。
- 需要演示数据时，按各服务 README 执行 seed 或重新生成索引。
