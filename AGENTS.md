# AGENTS.md

本文件适用于整个仓库。任何会话、智能体或维护者在本项目中开始工作时，都应先阅读本文件。

## 每次运行前

1. 先阅读根目录的 `AGENTS.md` 和 `CONTRIBUTING.md`。
2. 再按本次任务需要阅读 `README.md`、`docs/`、相关源码和测试。
3. 明确当前任务属于文档、后端、前端、测试、配置还是基础设施改动。
4. 涉及代码结构或提示词改动时，先阅读 `docs/code-structure-and-prompt-spec.md`。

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

## 分支与合并约定

- 代码改动默认从最新的 `main` 切出功能分支，不直接从部署分支开始开发。
- 功能分支完成后，先在该分支提交完整改动，再准备合并；提交说明除了中文标题外，正文也要写清楚背景、改动范围、验证结果和必要的后续说明。
- 如果本轮需要依赖本机 Windows 测试环境做真实运行、联调或界面验收，优先按标准流程先把功能分支合并到 `main`，再把 `main` 合并到 `codex/windows-local-deployment` 后在该分支验证；不要为了省事直接从 Windows 部署分支开始开发，也不要默认要求在 `main` 上完成本机运行验证。
- 合并代码时按下面顺序执行：

  1. 切回 `main`
  2. 拉取最新主分支代码：

     ```bash
     git pull --ff-only
     ```

  3. 把当前功能分支合并到最新的 `main`
  4. 如果存在本机 Windows 部署分支 `codex/windows-local-deployment`，切换到该分支并合并 `main`
  5. Windows 部署分支同步完成后，再切回 `main`

- Linux 部署分支是否同步，按用户当次要求执行；如果用户明确说“先不用管 Linux”，则不要擅自处理 Linux 部署分支。

## 开发约定

- 保持改动范围聚焦，不做与任务无关的重构。
- 优先沿用现有目录结构、命名方式和测试风格。
- 后端核心逻辑改动后，至少运行相关测试；影响面不明确时运行完整测试：

  ```bash
  pytest -q
  ```

- 涉及依赖或启动方式时，同步更新 README 或 docs 中对应说明。
- 不提交 `.env`、运行时上传文件、trace 输出、缓存、虚拟环境或本地 IDE 配置。
- 每次提交 git 时，提交标题和正文都使用中文描述；如需引用命令、路径、分支名或英文错误信息，可保留原文。
- 每次完成代码后，要为本轮新增或修改的关键逻辑补充清晰注释，说明目的、状态流转和边界条件；不要写“赋值给变量”这类空泛注释。

## CONTRIBUTING.md 使用要求

`CONTRIBUTING.md` 不是普通 README。它是给后续会话和智能体判断项目目标、当前阶段和历史改动用的协作上下文文件。

每次处理问题时：

1. 开始前先读 `CONTRIBUTING.md` 的项目目标、当前进度和最近改动。
2. 完成本轮改动后，在 `CONTRIBUTING.md` 的“处理记录”中追加一条记录。
3. 记录要说明本轮任务、分支、改了什么、验证了什么、还有哪些后续事项。

## 规范入口

- 代码结构与提示词规范：`docs/code-structure-and-prompt-spec.md`
- 兼容入口说明：`agent.md`（指向本文件和规范文件）

