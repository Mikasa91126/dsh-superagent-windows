# dsh-superagent 部署指南（Windows）

> 一个跑在 DSH（DeepSeek Harness）上的"虚拟开发同事"：在 GitHub Issue 里 @ 它，它自己认领、改代码、跑验证、开 PR、回帖汇报。
> 本文是在一台 Windows 11 机器上完整跑通后的实践记录（2026-11），包含原版只支持 Linux/macOS 所需的全部 Windows 适配补丁。原版是 DeepSeek 的研究原型（MIT），不是正式产品，可能有 bug，请当作实验项目对待。

---

## 0. 前置条件与测试基线

| 组件 | 基线 | 说明 |
| --- | --- | --- |
| OS | Windows 11 | 本文所有补丁针对 Windows；Linux/macOS 不需要这些补丁 |
| Node.js | 26.x（要求 22.19+ 或 24+） | DSH 运行时 |
| pnpm | 11.x | 构建插件用 |
| Git for Windows | 2.5x | **必须**，worker 依赖其中的 bash/sh |
| Python | 3.12 | 仅 prepare 命令的 `sh` 语义与可选派单工具需要 |
| GitHub CLI (gh) | 2.9x | agent 的身份 |
| DSH | 用固定版 CLI（见第 2 节） | 与你日常的桌面版 DSH 分开装 |
| 网络 | 能访问 github.com（可能需要本地代理） | gh API 直连通常可用，git 流量可能被重置，见第 7 节 |

**账号建议（重要）**：给 agent 单独注册一个 GitHub 小号，**不要用你自己的账号**。原因：
1. 自己 @ 自己不会产生通知，插件收不到请求；
2. 插件会跳过"agent 账号自己发出的评论/PR"，用本人账号会导致你在 Issue 里的评论跟进全部失效；
3. 小号出问题不影响你本人。

> 下文以 agent 小号 = `my-agent-bot`，你的主账号 = `my-main`，目标仓库 = `my-main/my-playground` 为例。

---

## 1. 组件总览

```
GitHub 仓库（你开 Issue @agent）
        ▲ notifications / issue 事件流
dsh-superagent 服务（superagent profile，端口 3082）
        │ 主 Session（Router，轻量模型）评估授权 → 建工单
        │ Worker Session（强模型）在独立 worktree 里干活 → push → 开 PR → 回帖
        ▼
gh-agent 包装器（小号身份） + 本地克隆（prepare 用）
```

可选：本地派单工作台（`extras/webui.py`，浏览器/Edge 窗口界面，替代手动开 Issue，见第 10 节）。

---

## 2. 安装固定版 dsh CLI（与桌面版隔离）

插件要求 `engines.dsh = ^0.2.1-alpha.2`，实测可用 `0.2.1-rc.3`。桌面版 DSH 可能是更高版本（如 0.2.2-rc.1），**不满足版本范围**，所以单独装一份 CLI：

```bash
npm install -g --prefix C:\Tools\dsh-superagent-cli @deepseek-ai/dsh@0.2.1-rc.3
C:\Tools\dsh-superagent-cli\dsh.cmd --version   # 应输出 0.2.1-rc.3
```

之后所有 `dsh …` 命令都用 `C:\Tools\dsh-superagent-cli\dsh.cmd`。

---

## 3. 获取插件源码并打 Windows 补丁

```bash
git clone https://github.com/deepseek-ai/dsh-superagent-prototype C:\Tools\dsh-superagent
```

`patches/` 目录里是全部补丁文件，按下方表格覆盖到对应位置（`github.ts` 有原版与单账号两个变体，二选一）：

| 补丁文件 | 目标位置 | 解决什么问题 |
| --- | --- | --- |
| `deployment.ts` | `src/deployment.ts` | 原版要求 stateDir 以 `/` 开头（POSIX 绝对路径），Windows 盘符路径会被拒绝。改为同时接受 `C:\…` / `C:/…` |
| `policy.ts` | `src/policy.ts` | 同上：Executor 工作目录校验只认 `/` 开头 |
| `cordis.patch.yml` | 仓库根目录 | **最关键**。原版预设的 shell 后端是 Linux 专用的 `bash-sandbox`，Windows 上 DSH 默认只注册 `pwsh` 工具，插件硬编码要求名为 `bash` 的工具，会报 `tools.restrict() names unknown global tool "bash"`。改为 `dsh-bash-local`（无沙箱的本地 bash 执行器）+ 只启用 `tool-bash`。插件整套设计依赖 bash 的 sh 包装器（gh shim、worker-gitconfig），Windows 上必须给它 bash |
| `github.ts` | `src/sources/github.ts` | **原版文件，默认就用它**。用专用 agent 小号（推荐）时不需要任何改动 |
| `github-single-account.ts` | `src/sources/github.ts`（改名替换） | **仅单账号部署需要**（agent 用你本人账号时）。它允许"agent 账号自己开的普通 Issue"进入事件流并视为人类请求（`human: true`），只放行普通 Issue，agent 自己的评论和 PR 仍被忽略（防自激循环） |

说明：`github-single-account.ts` 是单账号的权宜之计——原版会跳过 agent 账号自己发出的事件，而同一账号自己 @ 自己不会产生通知，所以在不设小号的情况下这套逻辑必须放宽。它的代价是评论跟进不可用（自己的评论仍被当作 agent 输出忽略），所以仍然推荐小号方案：小号部署时保持原版 `github.ts` 不动即可。

覆盖后构建：

```bash
cd C:\Tools\dsh-superagent
pnpm install
pnpm build          # 产物在 lib/，link 安装后运行的就是它
```

**pnpm 常见坑**：如果 `pnpm install` 报 `ENOENT: mkdir …pnpm\store\v11`，通常是 store 目录不存在或指向了 NTFS 之外的路径。处理：在 `%LOCALAPPDATA%\pnpm\store` 建目录，或在当前目录的 `pnpm-workspace.yaml` 里写 `storeDir: D:\pnpm-store`（pnpm 11 读这里而不是 .npmrc）。另外 Git Bash 里 `ln -s` 造的符号链接 Windows 原生程序（Node/pnpm）不可见，如需重定向请用 `mklink /J` junction 或 PowerShell 的 `New-Item -ItemType Junction`。

---

## 4. 创建 superagent profile 并安装插件

```bash
C:\Tools\dsh-superagent-cli\dsh.cmd superagent --from-default-profile web --dump-config
C:\Tools\dsh-superagent-cli\dsh.cmd plugin --profile superagent add "link:C:/Tools/dsh-superagent"
```

第一条从 web 模板生成 `%USERPROFILE%\.dsh\profiles\superagent`（只做一次；升级时**不要**重跑，会清掉配置）。第二条把插件以 link 方式装进该 profile（修改源码后 rebuild 即生效）。

---

## 5. 配置 agent 的 GitHub 身份（gh-agent）

给 agent 小号一个独立的 gh 配置目录，避免和你本人混用：

```bash
mkdir -p ~/.config/gh-agent
GH_CONFIG_DIR="$HOME/.config/gh-agent" gh auth login        # 交互式，登录小号
GH_CONFIG_DIR="$HOME/.config/gh-agent" gh api user --jq .login   # 应输出 my-agent-bot
GH_CONFIG_DIR="$HOME/.config/gh-agent" gh auth setup-git         # 让 git 凭据也走小号（可选）
```

把 `my-agent-bot` 加为目标仓库的协作者（有写权限），并接受邀请。若仓库是私有的，把仓库克隆到本地作为 prepare 的基础副本：

```bash
git clone https://github.com/my-main/my-playground C:\src\my-playground
```

---

## 6. profile 机器配置

编辑 `%USERPROFILE%\.dsh\profiles\superagent\cordis.patch.yml`（覆盖模板生成的 `[]`）：

```yaml
- id: webserver
  config:
    host: 127.0.0.1
    port: 3082
- id: dsh-superagent
  config:
    stateDir: C:\Users\<你>\.dsh\state\superagent
# 模型提供商：示例用 OpenAI 兼容的自定义网关；也可用你 DSH 里已有的 provider
- id: agent-default-model
  name: "@deepseek-ai/dsh-agent-default-model"
  config:
    provider: my-provider
    model: my-model
    reasoningEffort: low
- id: llm-pi-ai
  name: "@deepseek-ai/dsh-llm-pi-ai"
  config:
    providers:
      my-provider:
        displayName: My Provider
        api: openai-completions
        baseURL: https://your-endpoint/v1
        apiKeyEnv: MY_PROVIDER_API_KEY     # 密钥放在 DSH 的凭据存储或环境变量里
        models:
          - id: my-model
            contextWindow: 200000
            maxTokens: 32768
```

> 你自己的 DSH 已经配置过模型的话，把对应 provider 片段照搬即可。`apiKeyEnv` 指向的密钥需要对该服务进程可见（DSH 的 `~/.dsh/.credentials.yaml` 或启动环境变量）。

**不要**同时开两个 superagent 实例（stateDir 有锁，后启动的会报 `Lock file is already being held`）。

---

## 7. 启动服务（Windows 无 tmux）

原版 `scripts/dsh-superagent` 依赖 tmux + Unix Python，Windows 不可用，直接绕过：

**方式 A（日常）：隐藏后台进程** —— 用 `extras/start-hidden.ps1`，按文件头注释改三个路径变量后：

```powershell
pwsh -File C:\Tools\dsh-superagent\start-hidden.ps1
```

它做了四件事：设置 `GH_CONFIG_DIR`（agent 小号）、把 Git 的 `usr\bin` 加入 PATH（提供 bash/sh）、自动探测本地代理（7890）并设置 `HTTPS_PROXY`、以隐藏窗口启动 `node dsh.js --profile superagent --no-open`，日志写到 `service.log / service.err.log`。

**方式 B（调试）：前台运行** —— 在终端里先设同样的环境变量，然后 `C:\Tools\dsh-superagent-cli\dsh.cmd --profile superagent --no-open`，Ctrl-C 停止。

启动后打开日志里的地址（`http://127.0.0.1:3082/?token=…`）进入面板。

**网络注意**：`api.github.com`（gh 用）通常可直连；但 `github.com` 的 git 流量可能被重置（典型报错 `Recv failure: Connection was reset` 或 connect 超时）。有本地代理就按上面的方式带上 `HTTPS_PROXY`；没有代理时 gh 轮询仍工作，但 prepare 的 `git fetch` 会失败——启动代理后重启服务，再调用重试 API（见第 9 节）。

---

## 8. 面板初始设置（Source / Policy / Executor）

打开面板（或直接用管理 API），需要三块设置：

1. **Source → GitHub**：仓库 `my-main/my-playground`；agent CLI 填 **gh 可执行文件的绝对路径**（如 `C:\Program Files\GitHub CLI\gh.exe` 或 `C:\Users\<你>\gh-cli\bin\gh.exe`）。注意：插件用 `execFile` 直接执行该路径，**不能**指向 `.cmd`/`.bat` 包装器；账号隔离靠服务进程的 `GH_CONFIG_DIR` 环境变量（第 7 节已设）。可同时打开 `observeIssues/observePulls/observeComments` 开关作为通知的补充。
2. **Policy**：允许列表加入你的主账号（和任何你想授权的人）。
3. **Executor**：工作目录根（如 `C:\src\work`）、并发数（建议 2），以及 prepare 命令（首次执行任务前在根目录用 `sh` 运行，建独立工作副本）：

```sh
git -C C:/src/my-playground fetch --no-tags "https://github.com/$DSH_SUPERAGENT_GITHUB_REPOSITORY.git" "${DSH_SUPERAGENT_GITHUB_PR_HEAD:-HEAD}:refs/dsh-superagent/$DSH_SUPERAGENT_TICKET" && git -C C:/src/my-playground worktree add -b "agent/$DSH_SUPERAGENT_NAME" "$DSH_SUPERAGENT_DIR" "refs/dsh-superagent/$DSH_SUPERAGENT_TICKET"
```

管理 API 速查（全部带 header `x-orchestrator-request: 1`，Host 为 127.0.0.1:3082）：

```bash
curl -s -H 'x-orchestrator-request: 1' http://127.0.0.1:3082/orchestrator/api/state          # 健康/负载
curl -s -H 'x-orchestrator-request: 1' "http://127.0.0.1:3082/orchestrator/api/tickets?state=open"   # 工单列表
curl -s -X PUT -H 'x-orchestrator-request: 1' -H 'content-type: application/json' \
  http://127.0.0.1:3082/orchestrator/api/settings/executor \
  -d '{"value":{...},"revision":0}'                                                          # 保存设置块
curl -s -X POST -H 'x-orchestrator-request: 1' http://127.0.0.1:3082/orchestrator/api/tickets/<id>/retry  # 重试失败工单
```

---

## 9. 验证与重试

1. 用主账号在仓库开 Issue：`@my-agent-bot 给 README 末尾加一行「hello」，完成后开 PR`
2. 约 1 分钟内 Issue 出现 "On it" 回复，面板出现工单
3. 完成后收到 PR 链接与验证报告；合并 PR 由人完成，合并后工单自动结束
4. 失败处理：若 prepare 报 `git fetch` 网络错误 → 启动代理、重启服务、`POST /tickets/<id>/retry`（重试会重跑 prepare）。其他失败同样先看 `service.err.log`

**常见故障速查**：

| 现象 | 原因与处理 |
| --- | --- |
| `tools.restrict() names unknown global tool "bash"` | 预设补丁（cordis.patch.yml）没生效或没 rebuild；确认预设里是 `dsh-bash-local` + `tool-bash` |
| `$ .stateDir expect string to match regexp /^\//` | deployment.ts / policy.ts 补丁没覆盖 |
| 面板 404 / `Lock file is already being held` | 强杀进程留下的锁；确认旧 node 进程完全退出后重启即可 |
| `prepare command failed` | 网络（代理+重试），或 prepare 命令里的克隆路径写错 |
| Issue 里 @ 了没反应 | 作者不在允许列表 / agent 账号=操作者本人（小号方案下不会出现）/ 网络轮询失败看 `/sources` |
| gh 报 401 / 不能用 | `GH_CONFIG_DIR` 没设或没登录小号；`gh-agent api user` 验证 |

---

## 10. 可选：本地派单工作台

`extras/` 里附带一个本地 Web 界面（Python 标准库实现，无第三方依赖）：三栏布局、输入任务一键创建 Issue 并 @ agent、实时显示工单/PR、栏宽可调。

- 依赖：Python 3 + 已登录的 gh（用**你本人**的账号，Web 服务只用你的 gh 开 Issue；agent 动作仍走小号）
- 使用：把 `webui.py`、`app.ico`、`launch.vbs` 放进同一目录，双击 `launch.vbs`（或 `python webui.py`）；桌面快捷方式指向 `wscript.exe "<目录>\launch.vbs"`
- 默认仓库写在 `%APPDATA%\dsh-superagent-dispatch\config.json`，界面里可直接改

---

## 11. 安全与成本

- Worker 以你的 **OS 用户全权限**运行（danger-full-access），插件是研究原型、不构成安全边界；在意隔离的话给 agent 建单独的 Windows 用户账号
- agent 小号只给目标仓库写权限，不要给其它权限
- 每个任务消耗模型调用额度；任务写清、一个任务一件事，避免浪费
- 插件会改写 worker 的 git 配置并屏蔽你的个人凭据（`worker-gitconfig`），这是它的设计，不是异常
