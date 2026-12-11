# dsh-superagent · Windows 适配包

让 DeepSeek Harness（DSH）官方研究原型 [deepseek-ai/dsh-superagent-prototype](https://github.com/deepseek-ai/dsh-superagent-prototype) 在 Windows 11 上真正跑起来：在 GitHub Issue 里 @ 它，它自己认领、改代码、跑验证、开 PR、回帖汇报。

原版只支持 Linux / macOS。这里是一个在 Windows 11 上**完整跑通并投入使用**之后的实践记录：5 处源码补丁、一份逐步部署指南，以及一个可选的本地派单工作台。

> 原版是 DeepSeek 的研究原型（MIT），不是正式产品，可能有 bug，请当作实验项目对待。

---

## 为什么 Windows 上跑不起来

原版在 Windows 上有三个硬伤，缺一个都起不来：

**1. 绝对路径校验只认 POSIX 风格**

`src/deployment.ts` 与 `src/policy.ts` 里的 `absolute()` / `ExecutorConfigSchema` 用 `startsWith('/')` 判断绝对路径，`C:\...` 直接被拒绝，报 `expect string to match regexp /^\//`。

**2. shell 后端在 Windows 上不存在（最关键）**

插件预设的 shell 组是 `@deepseek-ai/dsh-bash-sandbox`，这是 Linux 专用实现；Windows 版 DSH 默认只注册 `pwsh` 工具，而插件整套设计（gh shim、worker-gitconfig、prepare 命令的 `sh` 语义）硬依赖一个名为 `bash` 的工具，启动即报：

```
tools.restrict() names unknown global tool "bash"
```

**3. 启动脚本依赖 tmux + Unix Python**

`scripts/dsh-superagent` 在 Windows 上没有对应物，得自己写一个后台启动/停止/看日志的替代品。

---

## 补丁清单

`patches/` 里的内容分两种形态，任选其一：

- `patches/windows-port.diff` —— 对上游 `8c32a9d` 的完整 `git diff`，`git apply` 即可；
- `patches/*.ts`、`patches/cordis.patch.yml` —— 改好的整文件，直接覆盖对应位置。

| 补丁文件 | 覆盖到 | 解决什么问题 |
| --- | --- | --- |
| `deployment.ts` | `src/deployment.ts` | `stateDir` 校验接受 `C:\…` / `C:/…`，不再只认 `/` 开头 |
| `policy.ts` | `src/policy.ts` | Executor 工作目录校验同上 |
| `cordis.patch.yml` | 仓库根目录 | 两套 preset 的 shell 组：`bash-sandbox` → `@deepseek-ai/dsh-bash-local`，只启用 `tool-bash` |
| `executor-dsh.ts` | `src/executor/dsh.ts` | 固定共享工作副本（`workspace` + `.dsh-superagent-ticket` 标记文件），避免每张工单都新建目录导致 prepare 反复失败 |
| `github.ts` | `src/sources/github.ts` | 原版文件，用专用 agent 小号时保持不动 |
| `github-single-account.ts` | `src/sources/github.ts`（改名替换） | 单账号权宜方案：本人账号同时当 agent 时，自己开的普通 Issue 允许入流（`human: true`），自己的评论和 PR 仍被忽略以防自激 |

`cordis.patch.yml` 那一条是整套补丁里最容易卡住的地方：`bash-sandbox` 在 Windows 上是空壳，不换掉就一直报找不到 `bash`。换成无沙箱的本地 bash 执行器并不会削弱策略——Worker Session 本来就是 `danger-full-access`、以操作者本人身份运行，插件自身不构成安全边界。

---

## 实测跑通

一台 Windows 11 + DSH CLI `0.2.1-rc.3` + Git for Windows + Node 26 的机器上，全链路跑通「Issue → 认领 → 改代码 → 自测 → 开 PR → 回帖」。

在公开仓库 [Mikasa91126/search-algo-visualizer](https://github.com/Mikasa91126/search-algo-visualizer) 上，agent 账号 `Mikasa91161` 从人类账号开的 Issue 里认领并合并了 6 个 PR：

| Issue | PR | 内容 |
| --- | --- | --- |
| #1 | #2 | 项目需求与设计文档 |
| #3 | #4 | 二分查找可视化页面与逐步动画 |
| #5 | #6 | 哈希表可视化模块（哈希函数 + 链地址法） |
| #7 | #8 | 并排对比模式与性能统计面板 |
| #9 | #10 | README、MIT LICENSE 与 AI 结对编程记录 |
| #12 | #13 | 标签页与播放控制的无障碍 aria 属性 |

---

## 快速开始

完整步骤（含 node/pnpm/gh 版本基线、profile 配置、`gh-agent` 小号隔离、prepare 命令、常见故障速查表）见 **[docs/windows-deploy.md](docs/windows-deploy.md)**。

三步概览：

```bash
git clone https://github.com/deepseek-ai/dsh-superagent-prototype C:\Tools\dsh-superagent
# 覆盖 patches/ 里的文件 → pnpm install && pnpm build
dsh plugin --profile superagent add "link:C:/Tools/dsh-superagent"
pwsh -File extras/start-hidden.ps1
```

---

## 仓库结构

```
patches/   5 处源码补丁（整文件 + 统一 diff）
extras/    start-hidden.ps1（后台启动）、launch.vbs、app.ico
           webui.py —— 本地派单工作台，三栏界面，直接创建 Issue 派单
docs/      windows-deploy.md —— 完整部署指南
```

`extras/webui.py` 只用 Python 标准库，无第三方依赖：左侧工单列表、中间对话式详情、右侧背景任务与系统状态，每 4 秒刷新；`/api/overview`、`/api/dispatch`、`/api/config` 可直接被其它程序复用。首次运行改一下 `DEFAULT_REPO` 即可。

---

## 注意

- Worker 以你的 **OS 用户全权限**运行（`danger-full-access`），插件是研究原型、不构成安全边界；在意隔离就给 agent 建单独的 Windows 用户账号。
- **给 agent 单独注册一个小号**，不要用本人账号：自己 @ 自己不会产生通知，且插件会跳过 agent 账号自己发出的评论/PR（防自激），用本人账号会导致评论跟进全部失效。
- 小号只给目标仓库写权限，不要给其它权限。
- 每个任务都消耗模型调用额度，任务写清、一个任务一件事。

---

## 许可与致谢

本仓库的补丁是对 [deepseek-ai/dsh-superagent-prototype](https://github.com/deepseek-ai/dsh-superagent-prototype)（MIT，Copyright © 2026 DeepSeek Harness Team）的衍生修改，同样以 MIT 发布，详见 [LICENSE](LICENSE) 与 [NOTICE.md](NOTICE.md)。

上游那一句「在 Issue 里 @ 它，它自己认领、改代码、跑验证、开 PR」的设计非常干净，这套补丁只是把它搬到 Windows 上——设计上的功劳全是上游的。
