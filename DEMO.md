# 课堂演示流程（按老师 5 条检查项顺序）

> 全程用**本机**演示，不需要打开虚拟机。仓库：https://github.com/zjy0626480/dsh-mini-agent

## 演示前准备（1 分钟）

1. 打开浏览器，登录 GitHub，停留在仓库页面：https://github.com/zjy0626480/dsh-mini-agent
2. 打开本机 PowerShell：`Win+R` → 输入 `powershell` → 回车。
3. 进入项目目录（后面所有命令都在这里执行）：

```powershell
cd "C:\Users\朱佳一\WorkBuddy\2026-11-29-16-27-19"
```

> 也可以直接双击项目文件夹里的 `START_CHAT.bat`，它会自动进入目录并启动聊天。
> **不要打开 `.env` 给老师看**，里面是本地 API Key。

### 想在 VS Code 里演示（和同学截图一样）

注意：如果窗口左下角显示 `SSH: connect.nmb1.seetaloud.com`，说明 VS Code 连的是**远程机器**，那里打开的是别的项目、`web_fetch` 也失败。要在 VS Code 里演示我们自己的 agent，按下面做：

1. 点左下角绿色远程按钮 → **Close Remote Connection**，回到本地窗口。
2. 菜单 **文件 → 打开文件夹**，选择：
   ```text
   C:\Users\朱佳一\WorkBuddy\2026-11-29-16-27-19
   ```
   也可以在本机 PowerShell 里执行：
   ```powershell
   code "C:\Users\朱佳一\WorkBuddy\2026-11-29-16-27-19"
   ```
3. 按 `` Ctrl+` ``（或菜单 **终端 → 新建终端**）打开集成终端。确认终端里不是 `root@SSH...`，而是本机路径。
4. 在终端里输入：
   ```powershell
   python -m dsh
   ```
   然后像下面检查项 2 那样输入问题。左侧可以打开 `dsh/tools/web_search.py`，一边看代码一边看终端输出，效果就和同学截图一样。

---

## 检查项 1：GitHub 开源、可互相学习和 star

**给老师看：**

- 仓库页面：https://github.com/zjy0626480/dsh-mini-agent
- 点右上角 **Star**，说明同学之间可以互相 star；
- 点 **Code** 标签，看文件树：`dsh/`、`tests/`、`scripts/`、`README.md`；
- 点 **Commits**，看 8 次提交：`51adbe4` → `5ce518e` → `c60e3c0` → `18bac85` → `bc1f68a` → `9e73c9b` → `730b987` → `a57f225`，说明是逐步开发的。

**给老师 clone 的命令（老师自己跑）：**

```bash
git clone https://github.com/zjy0626480/dsh-mini-agent.git
cd dsh-mini-agent
python -m pip install -r requirements.txt
cp .env.example .env
# 在 .env 里填自己的 DEEPSEEK_API_KEY
```

---

## 检查项 2：命令行聊天形式

**在 PowerShell 里启动：**

```powershell
python -m dsh
```

看到 `你:` 提示符后，输入：

```text
用 web_search 查 Python 3.13 的发布日期，再用 web_fetch 打开官网确认
```

**屏幕上依次出现：**

```text
[tool OK] web_search({'query': 'Python 3.13 release date', 'limit': 5}) 14秒左右
[tool OK] web_fetch({'url': 'https://www.python.org/downloads/release/python-3130/', ...}) 1~2秒
Python 3.13.0 正式版发布于 2024 年 10 月 7 日（来源：python.org 官方发布页）
```

**讲解话术：**

> 模型自己决定要调用工具，harness 把工具调用翻译成真实的 HTTP 请求，把结果回灌给模型，模型再给最终答案。这就是完整的 agent-loop。

**继续在同一个聊天里演示斜杠命令：**

```text
/tools
/history
/fork
/snapshot demo
/exit
```

- `/tools`：列出 `web_search`、`web_fetch` 两个工具；
- `/history`：显示消息序列和工具调用留痕；
- `/fork`：分叉独立会话，不污染原会话；
- `/snapshot demo`：快照写入 `snapshots/demo.json`。

也可以一次性提问、不进入交互：

```powershell
python -m dsh "用 web_search 查一下 Python 3.13 的发布日期"
```

---

## 检查项 3：web-search / web-fetch 开发进度 + 多 search backend 融合

### 3.1 指代码给老师看

| 文件 | 讲什么 |
|---|---|
| `dsh/tools/web_search.py:103` | DuckDuckGo 后端实现 |
| `dsh/tools/web_search.py:164` | Bing 后端实现 |
| `dsh/tools/web_search.py:186` | `BACKENDS` 后端注册表 |
| `dsh/tools/web_search.py:207` | RRF 融合：URL 去重、来源合并、按轮次交错 |
| `dsh/tools/web_search.py:293` | 多后端并行调度与失败隔离 |
| `dsh/tools/web_fetch.py:40` | 抓网页、用 BeautifulSoup 抽正文、去脚本样式、截断保护 |
| `dsh/tools/get_time.py:37` | 时区时间工具，供时效性问题取时间基准 |
| `dsh/agent.py:35` | agent-loop |
| `dsh/session.py` | 创建 / 分叉 / 留痕 / 快照 |
| `dsh/cli.py` | 命令行聊天 |

### 3.2 跑离线测试（证明不是嘴上说）

```powershell
python -m unittest discover -s tests -v
```

预期结尾：`Ran 12 tests ... OK`。覆盖搜索解析、正文提取、多后端融合去重、单后端故障隔离、agent-loop、会话快照。

### 3.3 现场演示多后端融合

```powershell
python -c "from dsh.tools.web_search import search; r=search('Python 3.13 release date', limit=5); print('engine=', r.data.get('engine')); [print(i+1, '['+'/'.join(x.get('sources',[]))+']', x['title'][:50]) for i,x in enumerate(r.data.get('results',[])[:5])]; print({k:(v['ok'],v['count'],v['ms']) for k,v in r.data.get('backends',{}).items()})"
```

真实输出（本机代理把 DuckDuckGo 挡成 502，所以由 Bing 后端返回；融合逻辑仍会同时请求两个后端并去重）：

```text
engine= bing
1 [bing] Welcome to Python .org
2 [bing] Download Python | Python .org
3 [bing] Python 3.15.2 documentation
4 [bing] Python 基础教程 | 菜鸟教程
5 [bing] 欢迎来到 Python - Python 编程语言
{'bing': (True, 5, 1135), 'duckduckgo': (False, 0, 6035)}
```

**讲解话术：**

> `web_search` 不是只调一个搜索源，而是同时请求 DuckDuckGo 和 Bing，两个请求并行发出、互不阻塞。返回后先按归一化 URL 去重，同一页面合并来源，再用 RRF（`1/(60+rank)`）算融合分，并按轮次从各后端交错取结果，保证每个后端都有代表结果。上面这组输出里 DuckDuckGo 被代理拦截、6 秒后标记失败，Bing 的 5 条结果照常返回，说明单后端故障不会拖垮整次搜索；耗时和错误都在 `backends` 字段里。单测覆盖了融合去重和单后端故障隔离。

演示后端顺序可配：

```powershell
$env:DSH_SEARCH_BACKENDS="bing,duckduckgo"
python -c "from dsh.config import settings_from_env; print(settings_from_env().search_backends)"
Remove-Item Env:\DSH_SEARCH_BACKENDS
```

输出：`bing,duckduckgo`。

### 3.4 现场演示 web_fetch

```powershell
python -c "from dsh.tools.web_fetch import fetch; r=fetch('https://www.python.org/downloads/release/python-3130/', max_chars=300); print('OK' if r.ok else 'FAIL'); print(r.content[:260])"
```

会打印官网正文，包含 `Release date: Oct. 7, 2024`。

---

## 检查项 4：GitHub 公开链接（供查重）

把这条链接发给老师：

```text
https://github.com/zjy0626480/dsh-mini-agent
```

**说明：**

- 公开仓库，API 已确认 `private=False`；
- 25 个文件全部可见，老师可直接 clone 后做代码查重；
- 仓库里没有真实 API Key：`.env` 已被 `.gitignore` 忽略，`.env.example` 里只有占位符；
- 代码为独立原创实现，未复制任何现成框架的源码。

---

## 检查项 5：token / agent2api 反代

**指给老师看这三处：**

1. `.env.example`：

```text
DEEPSEEK_BASE_URL=https://api.deepseek.com/v1
DEEPSEEK_API_KEY=sk-在这里填你的密钥
```

2. `dsh/config.py:71`：从环境变量读 `DEEPSEEK_BASE_URL`。

3. `README.md` 的「使用 agent2api 反代」小节。

**现场演示：换反代地址无需改代码**

```powershell
$env:DEEPSEEK_BASE_URL="http://127.0.0.1:8080/v1"
python -c "from dsh.config import settings_from_env; print('base_url =', settings_from_env().base_url)"
Remove-Item Env:\DEEPSEEK_BASE_URL
```

输出：`base_url = http://127.0.0.1:8080/v1`。

**讲解话术：**

> 只要把 `DEEPSEEK_BASE_URL` 指向 agent2api 反代地址、`DEEPSEEK_API_KEY` 填反代要求的 key，代码一行都不用改。这样 token 问题可以用反代解决。

---

## 收尾一句话总结（可以直接说）

> 这是一个独立实现的最小 agent harness：模型只负责决策，harness 负责把工具调用翻译成真实网络请求，再把结果回灌模型；同时用 session 保存消息和工具留痕，支持分叉和快照。web_search 聚合多个搜索后端并去重，web_fetch 抽取网页正文；模型接口通过环境变量配置，可接反代。代码全部原创。

---

## 附：如果老师坚持要在虚拟机里演示（可选）

虚拟机终端里按顺序执行：

```bash
git clone https://github.com/zjy0626480/dsh-mini-agent.git
cd dsh-mini-agent
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
nano .env          # 填入自己的 DEEPSEEK_API_KEY，Ctrl+O 保存，Ctrl+X 退出
python -m dsh
```

Ubuntu / Debian 若缺依赖：`sudo apt install -y python3 python3-pip python3-venv git`；
CentOS / Rocky：`sudo dnf install -y python3 python3-pip git`。

虚拟机 clone 失败时：在宿主机下载 ZIP（`https://github.com/zjy0626480/dsh-mini-agent/archive/refs/heads/main.zip`）放进共享目录，或 `cd /mnt/hgfs/你的共享目录/dsh-mini-agent` 后从 venv 那步继续。

**注意**：截图里那台远程 SSH 机器 `web_fetch` 报 `fetch failed`，网络不稳；优先用本机演示。
