# dsh：最小命令行智能体

一个从零实现的轻量 agent harness：模型负责理解与决策，harness 负责把模型发出的工具调用真正执行，并把结果送回模型。本仓库不包含任何现成 harness 项目的源码，所有代码均为本次作业独立编写。

功能：

- 命令行聊天，支持多轮上下文；
- DeepSeek OpenAI 兼容接口 + function calling；
- 三个工具：`get_time`（时区时间基准）、`web_search`（DuckDuckGo + Bing 并行检索、RRF 融合、URL 去重、来源标注）、`web_fetch`（抓取并提取正文）；
- 会话最小能力：创建、分叉、工具调用留痕、快照保存/恢复；
- 离线单元测试，不依赖网络和 API Key。

## 目录结构

```
dsh/
├── __init__.py          包说明
├── __main__.py          python -m dsh 入口
├── cli.py               命令行聊天与斜杠命令
├── agent.py             agent-loop：模型 → 工具 → 模型
├── llm.py               DeepSeek chat/completions 客户端
├── config.py            环境变量与 .env 读取
├── session.py           会话创建/分叉/留痕/快照
└── tools/
    ├── base.py          ToolResult / ToolSpec
    ├── registry.py      工具注册表与默认工具装配
    ├── web_search.py    搜索工具
    ├── web_fetch.py     抓取工具
    └── get_time.py      时间工具
tests/                   离线单元测试
.env.example             配置模板
```

## 安装

要求 Python 3.10 及以上。

```bash
python -m pip install -r requirements.txt
cp .env.example .env
```

编辑 `.env`，填入你自己的 DeepSeek API Key：

```
DEEPSEEK_API_KEY=sk-你的密钥
DEEPSEEK_BASE_URL=https://api.deepseek.com/v1
DEEPSEEK_MODEL=deepseek-chat
```

`.env` 已加入 `.gitignore`，不会被提交到 GitHub。

### 多搜索后端融合

`web_search` 会**并行**请求所有启用的后端，不会因为某一个后端先返回就提前结束：

1. 每个后端独立抓取并解析标题、URL、摘要；
2. 按归一化 URL 去重（去掉锚点、`utm_*` 等跟踪参数），同一页面保留一条并记录所有来源；
3. 用 Reciprocal Rank Fusion 计算 `score = Σ 1/(60 + rank)`，再按轮次从各后端交错取结果，保证每个后端都有代表结果；
4. 单个后端超时或被限流只标记失败，不影响其他后端，耗时和错误都记录在返回数据里。

启用的后端可用环境变量调整：

```bash
DSH_SEARCH_BACKENDS=bing,duckduckgo
```

默认是 `duckduckgo,bing`；在本机网络下 DuckDuckGo 可能被代理拦截，此时结果会标注 `[bing]`，融合流程仍会并行请求两个后端。

### 使用 agent2api 反代

代码只依赖 OpenAI 兼容的 `/chat/completions` 接口。如果用 agent2api 之类的反代管理 token，把 `.env` 里的地址指向反代即可，不需要改代码：

```bash
DEEPSEEK_BASE_URL=http://127.0.0.1:你的反代端口/v1
DEEPSEEK_API_KEY=反代要求的key
```

## 使用

Windows 下可以直接**双击项目根目录的 `START_CHAT.bat`**，它会自动进入项目目录并启动聊天（前提是已配好 `.env`）。

交互式聊天：

```bash
python -m dsh
```

单次提问（回答完直接退出）：

```bash
python -m dsh "用 web_search 查一下 Python 3.13 的发布日期"
```

聊天中的斜杠命令：

| 命令 | 作用 |
|---|---|
| `/help` | 显示帮助 |
| `/tools` | 列出已注册工具 |
| `/clear` | 清空消息，保留系统提示 |
| `/history` | 打印最近消息和工具调用条数 |
| `/fork` | 复制当前会话为新会话并切换过去 |
| `/snapshot [名称]` | 保存会话快照到 `snapshots/` |
| `/restore <路径>` | 从快照恢复会话 |
| `/model <模型名>` | 临时切换模型 |
| `/exit` | 退出 |

命令行参数：

```bash
python -m dsh --model deepseek-chat --max-rounds 6 --snapshot-dir mysnapshots
```

## 运行原理

一次用户输入的处理流程：

1. `cli.py` 把输入交给 `Agent.ask()`；
2. `session.py` 中的消息列表拼上系统提示与历史，发送给 `llm.py`；
3. 若模型返回 `tool_calls`，`agent.py` 解析参数并调用 `registry.py` 中对应的工具；
4. 工具执行结果写入 `session.tool_history`，同时作为 `role=tool` 消息追加回会话；
5. 重复第 2–4 步，直到模型给出最终文本或达到 `--max-rounds` 上限。

快照是会话状态（消息、工具留痕、父会话 ID）的深拷贝 JSON，可用于断点续聊；`/fork` 生成的子会话拥有独立副本，不会污染原会话。

## 测试

```bash
python -m unittest discover -s tests -v
```

测试通过 mock 网络请求验证搜索结果解析、正文提取、工具注册表、agent-loop 和会话快照，不需要 API Key，也不需要联网。

## 推送到 GitHub（SSH）

如果不想操作网页，只要有一个带 `repo` 权限的 GitHub Personal Access Token，可以一键完成建仓库、添加 SSH key 和推送：

```bash
GITHUB_TOKEN=你的token python scripts/publish.py dsh-mini-agent
```

token 只从环境变量读取，不会写进任何文件。

手动方式如下：

```bash
ssh-keygen -t ed25519 -C "你的GitHub邮箱" -f ~/.ssh/id_ed25519_dsh -N ""
cat ~/.ssh/id_ed25519_dsh.pub
```

把输出的公钥整行复制到 GitHub → Settings → SSH and GPG keys → New SSH key， title 随意，key type 选 Authentication Key。然后：

```bash
ssh -T git@github.com
git remote add origin git@github.com:你的用户名/你的仓库名.git
git branch -M main
git push -u origin main
```

如果 `ssh -T git@github.com` 提示 22 端口连接被拒，改用 GitHub 的 443 端口：在 `~/.ssh/config` 的 `Host github.com` 下写成 `HostName ssh.github.com` 和 `Port 443`，其余命令不变。

## 隐私说明

API Key 只通过环境变量或本地 `.env` 读取，不会进入消息历史、工具结果或快照文件。提交前请确认没有把 `.env` 加入版本库。
