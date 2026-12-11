# NOTICE

本仓库不是从零实现的软件，而是对一个 MIT 项目的 Windows 适配。

## 上游

- 项目：`dsh-superagent-prototype`
- 地址：https://github.com/deepseek-ai/dsh-superagent-prototype
- 许可：MIT，Copyright (c) 2026 DeepSeek Harness Team
- 本仓库补丁基线：commit `8c32a9d`

`patches/` 下的 `deployment.ts`、`policy.ts`、`github.ts`、`github-single-account.ts`、`executor-dsh.ts`、`cordis.patch.yml` 均为上游文件的修改版本，`patches/windows-port.diff` 是对同一基线的统一 diff。按 MIT 要求，上游版权声明保留在 [LICENSE](LICENSE) 中。

## 本仓库新增

- 上述 5 处 Windows 适配改动（盘符路径校验、shell 后端替换、共享工作副本、单账号事件放行）
- `extras/start-hidden.ps1`：Windows 后台启动（隐藏窗口、自动探测本地代理、设置 `GH_CONFIG_DIR`）
- `extras/webui.py`、`extras/launch.vbs`、`extras/app.ico`：本地派单工作台
- `docs/windows-deploy.md`：Windows 部署指南

以上新增部分同样以 MIT 发布，Copyright (c) 2026 Mikasa91126。

## 商标与归属

DeepSeek、DeepSeek Harness 及相关名称归其权利人所有。本仓库为第三方实践记录，非官方发布，不代表 DeepSeek 立场。
