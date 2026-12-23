# Agent 企业级部署最小 MVP（10 分钟走通全链路）

把课程 9-6 的「Agent 内核」装进一个能测试、能打包、能上线的服务。
**离线可跑**，不需要 API Key；等你把 `agent_core.py` 的 `triage()` 换成真实模型，部署链路一个字都不用改。

## 一张图看清这几个词的关系

```
  你改代码 ──git commit──▶ GitHub 仓库
                              │
                   push 触发 CI（.github/workflows/ci.yml）
                              │
                  ① pytest 测试  ② docker build 构建镜像
                              │
                    镜像（= 代码 + 依赖 + 运行环境的快照）
                              │
                   CD：推镜像仓库 → 服务器 docker compose up -d
                              │
                    FastAPI 服务对外提供 /ask 接口
```

| 名词 | 一句话 | 在本项目里看哪个文件 |
| --- | --- | --- |
| **Git** | 给代码拍快照、留历史、多人协作 | `.gitignore`；下面 `git init / commit` 那几步 |
| **FastAPI** | 用 Python 写 HTTP 接口的框架：路由 + 自动校验 + 自动生成接口文档 | `app.py`（`/ask`、`/health`、`/ready`、`/metrics`） |
| **Docker 镜像** | 把程序和依赖打包成一个「到处都能跑」的只读模板；跑起来的实例叫容器 | `Dockerfile`、`.dockerignore` |
| **CI** | 每次提交自动跑测试、构建，坏代码进不了主干 | `.github/workflows/ci.yml` 的 `test` + `build-image` |
| **CD** | 通过之后自动把镜像发到服务器并重启 | 同上，把 `push: false` 改成 `true` 并加部署步骤 |
| **企业级部署** | 不是「能跑」，而是「探针、日志、资源上限、权限、回滚、边界」都有交代 | `app.py` 中间件 + `Dockerfile` 非 root + `docker-compose.yml` 限额 |

## 动手路线（按顺序敲，每步都能看到东西）

以下命令都在 `agent-deploy-mvp/` 目录下执行。
**注意**：不要沿用父目录 `Part VII 大模型应用` 激活的 `.venv`（那里没装 uvicorn），本项目自带独立 `.venv`，所有命令都用 `.venv/bin/python` 执行。

### 第 0 步：准备独立虚拟环境（首次）

```bash
cd "agent-deploy-mvp"
/opt/homebrew/bin/python3 -m venv .venv
.venv/bin/pip install -r requirements.txt -i https://mirrors.aliyun.com/pypi/simple/
```

> 为什么每个项目一个 `.venv`：依赖隔离，A 项目的包不会污染 B 项目；`.venv/` 已在 `.gitignore` 里，不会进 git。

### 第 1 步：感受 FastAPI（本地直接跑）

```bash
.venv/bin/python -m uvicorn app:app --reload --port 8000
```

另开一个终端试：

```bash
curl -s http://127.0.0.1:8000/health
curl -s -X POST http://127.0.0.1:8000/ask -H 'Content-Type: application/json' \
     -d '{"question":"生产环境订单系统大面积中断"}'
curl -s http://127.0.0.1:8000/metrics
```

浏览器打开 `http://127.0.0.1:8000/docs`，FastAPI 自动生成的接口文档就在那儿（这是它比 Flask 多送的东西）。
停掉服务：`Ctrl+C`。

### 第 2 步：感受 CI 里的测试

```bash
.venv/bin/python -m pytest -q
```

5 个测试断言接口契约。GitHub Actions 里每次 push 都会自动跑这一条。

### 第 3 步：感受 Git → CI 的触发

```bash
git init
git add .
git commit -m "init: agent deploy mvp"
```

把仓库推到 GitHub（新建空仓库后）：

```bash
git remote add origin https://github.com/<你的用户名>/agent-deploy-mvp.git
git branch -M main
git push -u origin main
```

打开该仓库的 **Actions** 标签页，就能看到 CI 自动跑起来：`test` 通过 → `build-image` 构建镜像。
以后每次 `git push` 都会重跑一遍；测试挂了，构建不会执行。

### 第 4 步：感受 Docker 镜像（先启动 Docker Desktop）

```bash
docker build -t agent-triage-mvp:local .
docker images agent-triage-mvp
docker run --rm -p 8000:8000 agent-triage-mvp:local
```

或用 Compose 一键带资源限制启动：

```bash
docker compose up -d --build
docker compose ps        # 看 STATUS 里的 healthy
curl -s -X POST http://127.0.0.1:8000/ask -H 'Content-Type: application/json' -d '{"question":"登录报错"}'
docker compose logs      # 看结构化 JSON 日志
docker compose down
```

**镜像和容器的区别**：`docker build` 产出的是「安装包」（镜像），`docker run` 跑起来的是「装好正在运行的程序」（容器）。同一份镜像可以起多个容器。

### 第 5 步：从 CI 走到 CD

CI 的 `build-image` 现在 `push: false`，只证明「镜像能构建」。
要变成真正的 CD，只需三步：

1. GitHub 仓库 → Settings → Secrets，配镜像仓库账号（如 GHCR 的 `GITHUB_TOKEN` 已自带）；
2. workflow 里加 `docker/login-action`，并把 `push: false` 改为 `push: true`，`tags` 指向 `ghcr.io/<用户>/agent-triage-mvp:${{ github.sha }}`；
3. 服务器上 `docker compose pull && docker compose up -d`（或接 Argo CD / 云厂商的容器服务自动拉取）。

版本号用 `github.sha`，出事就能 `docker compose up -d` 切回上一个 commit 的镜像——这就是回滚。

## 这套 MVP 已经具备、以及还不具备的「企业级」

已具备（都是几行代码的事）：探针、结构化日志 + request_id、输入校验、资源上限、非 root 容器、镜像版本可回滚、P1 需人工审批的边界。

距离真正上生产还差（按优先级）：

1. **真实模型接进来**：替换 `agent_core.triage()`，API Key 走环境变量/密钥管理，绝不进 git 镜像；
2. **可观测性**：`/metrics` 换成 Prometheus + Grafana，日志进 ELK / 云日志，接 token 与费用仪表盘（呼应 9-7 的刹车表）；
3. **超时与并发**：给模型调用加超时、重试与限流，防止慢请求拖垮服务；
4. **持久化与审计**：对话/轨迹落库，P1 审批走真实工单流（呼应 9-5 的 checkpointer + interrupt）；
5. **安全与评测**：容器镜像扫描、依赖漏洞扫描、上线前跑评测集（呼应 9-7）。

> 对照 9-8 讲义的 FDE 自检表：这个 MVP 演示的是第 2 条（解法可依赖）、第 3 条（清楚模型边界）、第 5 条（能量化）。把「能跑」变成「别人敢用」，靠的就是上面这些工程件，而不是换更大的模型。

> GitHub 仓库：https://github.com/lovestudyzzj/agent-deploy-mvp
