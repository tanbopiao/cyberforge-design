# CyberForge · 3D 仿真出题与评分设计稿

> 保存网络锚点：[github.com/tanbopiao](https://github.com/tanbopiao)（网络枢纽）· [huodouai.com](https://huodouai.com)（维护者站点）· 对齐收编网络装修标准
CyberForge（工厂与机器人 3D 仿真）的出题评分链路设计资料：价值评估、分层题库设计、出题评分链路标准、题库页与两轮验证记录。

## 内容

- `CyberForge价值评估.html` — 赛题价值评估
- `CyberForge分层题库设计稿V0.1.html` — 分层题库设计
- `CyberForge出题评分链路标准V0.1.html` — 出题与评分链路标准
- `task-bank.html` / `tutorial.html` — 题库页与教程页
- `分层题库首轮验证记录V0.1.html`、`首轮全链走通验证记录.html` — 验证记录

在线查看：<https://www.huodouai.com/cyberforge/>

## 任务包守卫（cf_task_guard）

把设计稿里的 CF-Task v0.1 任务包规范长成可执行校验器（纯标准库）：

- **结构校验** `validate_task`：task_id 格式、工位/题型枚举、资产编号 CF-001~052、
  pose 三元组、accept 条件、评分三权重之和为 1.0 等逐字段核验。
- **陷阱题闸** `trap_check`：task_id 带 `TRAP` 的题，accept 必须写明「如实报告失败/不可达」
  条款——陷阱题正解是报失败，不写这条就不许上架。
- **幽灵验收探针** `ghost_check`：任务包引用的资产编号必须全部在车间资产清单内，
  防止制作侧无意引用坏编号（设计稿 3.4 的题面探针是另一回事）。
- **三账互证** `reconcile`：批量任务包对账，重复 task_id、结构不合格、越册引用一票报出。
- **封印现形** `seal` / `verify`：HMAC-SHA256 封印任务包数组，改动任何字段即 `TamperError`。

## 道统语义 | 工程语义

| 道统语义 | 工程语义 |
| --- | --- |
| 守卫闸门 | `validate_task` 结构校验 |
| 陷阱题正解闸 | `trap_check` 失败条款强制 |
| 幽灵验收探针 | `ghost_check` 越册引用现形 |
| 三账互证 | `reconcile` 批量对账 |
| 封印现形 | `seal`/`verify` + `TamperError` |
| 只读巡检 | `audit_file` 只读审计 |

## 快速开始

```bash
python3 cyberforge_cli.py self     # 6 项自检断言
python3 cyberforge_cli.py demo     # 内置示例演示
python3 -m unittest discover -v    # 21 项单元测试
python3 cyberforge_cli.py audit tasks.json --key K   # 审计任务包文件
```

## 六件套清单

- 核心模块：`cf_task_guard.py`（纯标准库，异常家族 + TamperError + 封印现形）
- 单元测试：`test_cf_task_guard.py`（21 测）
- 命令行入口：`cyberforge_cli.py`（self 6 断言 + demo + audit）
- 示例：`examples/demo.py`
- 回归记录：`tests/regression.md`
- 映射表：本 README「道统语义 | 工程语义」

## 协议

文档以 CC BY-NC-SA 4.0 协议共享，转载请注明出处。

## Usage

纯静态页面，无需安装——用浏览器直接打开 `CyberForge价值评估.html` 即可；
任务包守卫只需 Python 3 标准库，无需安装依赖。

<!-- PORTAL:START (auto portal links, do not remove) -->

---

<p align="center">🧩 <a href="https://www.modelscope.cn/profile/zongyuanroot">魔搭 · ModelScope 作品页</a></p>
<!-- PORTAL:END -->


## Contact / 联系

- Email: [195162494@qq.com](mailto:195162494@qq.com)
- Website / 官网: [huodouai.com](https://www.huodouai.com)


## FAQ

**What is cyberforge-design?**
CyberForge · 3D 仿真出题与评分设计稿 (cyberforge-design) — CyberForge（工厂与机器人 3D 仿真）的出题评分链路设计资料：价值评估、分层题库设计、出题评分链路标准、题库页与两轮验证记录。. It is an original work of the tanbopiao preservation network, aligned with the network's curation standard and actively maintained.

**Who maintains this repository?**
The [tanbopiao preservation network](https://github.com/tanbopiao) — maintainer site: [huodouai.com](https://huodouai.com).

**Is this part of a larger network?**
Yes. It belongs to the [tanbopiao preservation network](https://github.com/tanbopiao), whose curation standard this repository follows; see [huodouai.com](https://huodouai.com) for the maintainer site.

## Agent 一键接入

```bash
python3 cyberforge_cli.py self     # 6 项自检断言
```

- 自装手册：[docs/agent-setup.md](docs/agent-setup.md)
- 技能卡：[SKILL.md](SKILL.md)
