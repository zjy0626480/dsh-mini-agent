# 课堂演示脚本（5 分钟）

## 1. 先打开仓库给老师看

浏览器打开：

https://github.com/zjy0626480/dsh-mini-agent

给老师看三处：

- **README.md**：项目说明、目录结构、使用方法、斜杠命令表；
- **文件树**：`dsh/`（核心代码）、`tests/`（10 个单测）、`scripts/publish.py`（发布脚本）；
- **Commits**：4 次提交 `51adbe4` / `5ce518e` / `c60e3c0` / `18bac85`，说明是逐步开发完成的。

如果老师要在自己机器上运行，clone 地址：

```bash
git clone https://github.com/zjy0626480/dsh-mini-agent.git
cd dsh-mini-agent
python -m pip install -r requirements.txt
cp .env.example .env
# 在 .env 里填入自己的 DEEPSEEK_API_KEY
```

## 2. 本地演示聊天（重点）

在项目目录执行：

```bash
python -m dsh
```

然后输入这句，能同时触发两个工具：

```text
用 web_search 查 Python 3.13 的发布日期，再用 web_fetch 打开官网确认
```

屏幕上会出现类似：

```text
[tool OK] web_search({'query': 'Python 3.13 release date'}) 10817ms
[tool OK] web_fetch({'url': 'https://www.python.org/downloads/release/python-3130/', ...}) 376ms
Python 3.13.0 正式版于 2024 年 10 月 7 日发布（来源：python.org 官方发布页）。
```

这就证明了 agent-loop 是完整的：模型发工具调用 → harness 真去联网 → 结果回灌模型 → 模型给最终答案。

## 3. 演示会话能力

在同一个聊天里依次输入：

```text
/tools
/history
/fork
/snapshot demo
/exit
```

对应讲解：

- `/tools`：工具注册表里有两个工具；
- `/history`：消息序列和工具调用留痕；
- `/fork`：分叉出独立会话，不污染原会话；
- `/snapshot demo`：快照写入 `snapshots/demo.json`，可断点恢复。

## 4. 演示测试

```bash
python -m unittest discover -s tests -v
```

预期输出 `Ran 10 tests ... OK`。说明搜索解析、正文提取、agent-loop、会话快照都有离线测试覆盖，不联网也能跑。

## 5. 老师问代码在哪，指这几个文件

| 文件 | 讲什么 |
|---|---|
| `dsh/agent.py` | agent-loop：模型 → 工具 → 结果 → 下一轮 |
| `dsh/session.py` | 会话创建 / 分叉 / 工具留痕 / 快照 |
| `dsh/tools/web_search.py` | DuckDuckGo 优先、Bing 兜底的搜索工具 |
| `dsh/tools/web_fetch.py` | 抓取网页并提取正文 |
| `dsh/cli.py` | 命令行聊天与斜杠命令 |
| `dsh/llm.py` | DeepSeek OpenAI 兼容接口调用 |

## 6. 老师检查项对照

| 检查项 | 本仓库对应 |
|---|---|
| GitHub/Gitee 开源、可互相学习和 star | 公开仓库 https://github.com/zjy0626480/dsh-mini-agent |
| 命令行聊天形式 | `python -m dsh`，多轮对话 + 斜杠命令 |
| web-search / web-fetch 开发进度 | `dsh/tools/web_search.py`、`dsh/tools/web_fetch.py`，均有单元测试 |
| 多 search backend 融合 | web_search 聚合 DuckDuckGo + Bing，URL 去重、来源标注；`DSH_SEARCH_BACKENDS=bing,duckduckgo` 可调顺序 |
| GitHub 公开链接 | 同上，已确认 `private=False` |
| token / agent2api 反代 | `.env` 中把 `DEEPSEEK_BASE_URL` 指向反代地址即可，代码无需修改 |

## 7. 一句话总结（可以直接说）

> 这是一个独立实现的最小 agent harness：模型只负责决策，harness 负责把工具调用翻译成真实的网络请求，再把结果送回模型；同时用 session 保存消息和工具留痕，支持分叉和快照。代码全部原创，没有复制现成框架源码。

> 注意：演示时不要打开 `.env` 给老师看，里面是本地 API Key。仓库本身不包含真实密钥。

---

## 附：在 VMware 虚拟机里运行（Ubuntu / Debian）

打开虚拟机终端，按顺序复制粘贴：

```bash
sudo apt update
sudo apt install -y python3 python3-pip python3-venv git
git clone https://github.com/zjy0626480/dsh-mini-agent.git
cd dsh-mini-agent
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
nano .env
```

在 `nano` 里把第一行改成你自己的密钥：

```text
DEEPSEEK_API_KEY=sk-你的真实密钥
```

按 `Ctrl+O` 回车保存，`Ctrl+X` 退出。然后：

```bash
python -m dsh
```

输入演示问题：

```text
用 web_search 查 Python 3.13 的发布日期，再用 web_fetch 打开官网确认
```

退出虚拟环境：`deactivate`。

### CentOS / Rocky 虚拟机

把安装命令换成：

```bash
sudo dnf install -y python3 python3-pip git
python3 -m venv .venv    # 若提示缺 python3-venv，先 sudo dnf install python3-virtualenv
```

其余命令相同。

### 虚拟机里 clone 失败怎么办

如果虚拟机访问 GitHub 不通，就在宿主机把项目文件夹复制到虚拟机的共享目录，然后：

```bash
cd /mnt/hgfs/你的共享目录/dsh-mini-agent
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python -m dsh
```

或者在虚拟机浏览器下载 ZIP：

```text
https://github.com/zjy0626480/dsh-mini-agent/archive/refs/heads/main.zip
```

解压后进入 `dsh-mini-agent-main` 目录，按上面的 venv / pip / `.env` 步骤继续。
