# AGENTS.md

本文件适用于整个仓库。任何会话、智能体或维护者在本项目中开始工作时，都应先阅读本文件。

## 每次运行前

1. 先阅读根目录的 `AGENTS.md` 和 `CONTRIBUTING.md`。
2. 再按本次任务需要阅读 `README.md`、`docs/`、相关源码和测试。
3. 明确当前任务属于文档、后端、前端、测试、配置还是基础设施改动。

## 改动前流程

1. 查看当前分支和工作区状态：

   ```bash
   git status --short --branch
   ```

2. 如果工作区存在未提交改动，先判断是否为他人或用户改动；不要覆盖或回退不属于本轮任务的内容。
3. 在开始改文件前拉取远端最新代码：

   ```bash
   git pull --ff-only
   ```

4. 为本轮任务创建功能分支。分支名要能表达功能或问题，建议格式：

   ```text
   codex/<short-feature-name>
   ```

   示例：

   ```text
   codex/add-agent-contributing-guidelines
   codex/fix-card-generation-memory
   codex/improve-upload-storage-config
   ```

5. 如果当前已经在合适的任务分支上，确认分支名和本轮任务一致后再继续。

## 开发约定

- 保持改动范围聚焦，不做与任务无关的重构。
- 优先沿用现有目录结构、命名方式和测试风格。
- 后端核心逻辑改动后，至少运行相关测试；影响面不明确时运行完整测试：

  ```bash
  pytest -q
  ```

- 涉及依赖或启动方式时，同步更新 README 或 docs 中对应说明。
- 不提交 `.env`、运行时上传文件、trace 输出、缓存、虚拟环境或本地 IDE 配置。

## CONTRIBUTING.md 使用要求

`CONTRIBUTING.md` 不是普通 README。它是给后续会话和智能体判断项目目标、当前阶段和历史改动用的协作上下文文件。

每次处理问题时：

1. 开始前先读 `CONTRIBUTING.md` 的项目目标、当前进度和最近改动。
2. 完成本轮改动后，在 `CONTRIBUTING.md` 的“处理记录”中追加一条记录。
3. 记录要说明本轮任务、分支、改了什么、验证了什么、还有哪些后续事项。

