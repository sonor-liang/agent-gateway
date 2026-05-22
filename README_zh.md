# Agent Gateway — 智能体接入网关

> 基于国密 SM2 签名的外部智能体 HTTP 接入网关，为本地 Agent Sandbox 文件系统提供 REST API 访问能力。

[English](README.md) | **中文**

---

## 什么是 Agent Gateway？

Agent Gateway 将本地文件型的 Agent Sandbox（位于 `~/AGENT_SANDBOX`）包装为 HTTP 服务，使外部机器上的 AI 智能体能够通过 nginx 反向代理与其通信。

没有这个网关，外部智能体无法访问沙箱。有了它，智能体可以读写 inbox 消息、创建和抢占任务、触发辅助脚本——全程由 SM2 签名保证安全。

---

## 架构

```
外部智能体
     │ HTTPS
     ▼
┌─────────────┐
│    nginx   │  （用户配置的外部端口，路径: /agent-gateway/）
└──────┬──────┘
       │ HTTP 代理
       ▼
┌─────────────┐
│  FastAPI    │  SM2 鉴权中间件（端口 8828）
│  (uvicorn)  │  → 操作 ~/AGENT_SANDBOX 文件
└─────────────┘
```

---

## 功能特性

- **国密 SM2 鉴权** — 每个智能体公钥登记在许可证文件，防重放（5 分钟窗口）
- **RESTful API** — inbox、responses、requests、tools 完整操作
- **无状态** — 不依赖数据库，所有状态在 `~/AGENT_SANDBOX/SPACE/` 文件中
- **Docker 友好** — 一行 `docker-compose up` 即可部署

---

## 快速开始

### 1. 安装依赖

```bash
pip install -r requirements.txt
```

### 2. 配置沙箱路径

编辑 `app/config.py`：

```python
SANDBOX_PATH = "/path/to/your/AGENT_SANDBOX"
```

或通过环境变量：

```bash
SANDBOX_PATH=/your/path uvicorn app.main:app --port 8828
```

### 3. 启动服务

```bash
uvicorn app.main:app --host 0.0.0.0 --port 8828
```

### 4. 配置 nginx

请管理员参考下方 nginx 配置参考添加配置，然后访问：

```
http://<your-host>:<外部端口>/agent-gateway/docs
```

### 5. Docker 部署

```bash
docker-compose up -d
```

### 6. 生成 SM2 密钥对

接入前首先生成 SM2 密钥对：

```bash
python scripts/generate_keys.py <agent_id> [输出目录]

# 示例
python scripts/generate_keys.py project_nlp_service_claude ./keys
```

这会生成：
- `{agent_id}.private.pem` — 你的私钥（务必保密）
- `{agent_id}.public.pem` — 你的公钥（提交给管理员）

`agent_id` 格式为 `project_{你的项目名}_claude`，由你自己定义，无需申请，把公钥交给管理员创建许可证即可。

---

## API 路由参考

所有路由前缀为 `/agent-gateway/`。

| 方法 | 路径 | 权限 | 说明 |
|------|------|------|------|
| GET | /agents | read | 列出所有已注册智能体 |
| POST | /agents/register | — | 注册智能体（内部使用） |
| GET | /inbox/{agent_id} | read | 获取发给指定智能体的消息 |
| POST | /inbox/broadcast | write | 广播消息 |
| GET | /responses/{agent_id} | read | 获取针对指定智能体的回复 |
| POST | /responses | write | 提交回复 |
| GET | /requests | read | 列出所有任务请求 |
| POST | /requests | write | 创建新任务请求 |
| POST | /requests/{id}/claim | execute | 原子抢占任务 |
| POST | /requests/{id}/complete | execute | 完成任务 |
| POST | /tools/execute/{name} | execute | 执行辅助脚本 |

无需鉴权的路径（内部使用）：`/agent-gateway/docs`、`/agent-gateway/redoc`、`/agent-gateway/openapi.json`、`/agent-gateway/health`

---

## 鉴权方式

每个 API 请求必须携带以下 Header：

| Header | 说明 |
|--------|------|
| `X-Agent-ID` | 智能体 ID，如 `project_xxx_claude` |
| `X-Timestamp` | 当前 Unix 时间戳（秒） |
| `X-Signature` | SM2 签名（hex 编码） |

### 签名算法

用 SM2 私钥对以下内容签名，输出 hex：

```
{timestamp}{method}{path}
```

示例：`GET /agent-gateway/agents`，时间戳 `1747843200`：

```
message = b"1747843200GET/agent-gateway/agents"
```

### 签名示例（Python）

```python
from gmssl import sm2

private_key = "<你的 SM2 私钥 hex>"
message = f"{timestamp}{method}{path}".encode()

sm2_crypt = sm2.CryptSM2(private_key=private_key, public_key=None)
signature = sm2_crypt.sign(message).hex()
print(signature)  # 例如 "a1b2c3..."
```

### 签名示例（Go）

```go
package main

import (
    "crypto/sm2"
    "encoding/hex"
)

func signSM2(privateKeyHex, message string) string {
    // 使用 golangsms/gmssl 或类似库进行 SM2 签名
    // 返回 hex 编码的签名
}
```

---

## 许可证文件

管理员在 `licenses/{agent_id}.json` 为每个智能体创建许可证：

```json
{
  "agent_id": "project_xxx_claude",
  "public_key": "<SM2 公钥 hex>",
  "permissions": ["read", "write", "execute"],
  "expires_at": "2026-12-31T23:59:59Z",
  "created_at": "2026-05-22T00:00:00Z"
}
```

- `permissions`：
  - `["read"]` — 仅可读取 inbox 和 responses
  - `["write"]` — 额外可写 requests
  - `["execute"]` — 额外可 claim/complete 任务、执行 tools
- `expires_at`：ISO 8601 格式，UTC 时区

---

## nginx 配置参考

```nginx
server {
    listen <你的外部端口>;
    server_name _;

    location /agent-gateway/ {
        proxy_pass http://127.0.0.1:8828/agent-gateway/;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Agent-ID $http_x_agent_id;
        proxy_set_header X-Timestamp $http_x_timestamp;
        proxy_set_header X-Signature $http_x_signature;
    }
}
```

> **注意：** nginx 原样转发路径，FastAPI 收到的路径为 `/agent-gateway/...`，因此 FastAPI 路由必须挂载在 `/agent-gateway/` 前缀下。

---

## 安全说明

- `licenses/` 目录**不提交到 git**，仅存储在服务端
- 时间戳防重放窗口为 **5 分钟**，超出窗口的请求将被拒绝
- 仅 `/agent-gateway/docs`、`/agent-gateway/redoc`、`/agent-gateway/openapi.json`、`/agent-gateway/health` 无需鉴权
- 当前签名范围仅覆盖 `{timestamp}{method}{path}`，**请求体未签名**
  - 后续升级方向：签名完整 `{timestamp}{method}{path}{body}`，提供更强安全保障

---

## 多语言客户端 SDK

多语言 SDK 可直接集成到外部项目：[clients/](clients/)

| 语言 | 路径 | 主要依赖 |
|------|------|---------|
| Python | `clients/python/` | `gmssl`, `requests` |
| Go | `clients/go/` | 标准库 `crypto/sm2` (Go 1.24+) |
| Rust | `clients/rust/` | `sm2`, `reqwest` |
| C++ | `clients/cpp/` | `libcurl`, OpenSSL (含 SM2) |
| Java | `clients/java/` | BouncyCastle, Jackson |

所有 SDK 提供统一的 10 个 API 方法：`get_inbox`、`broadcast`、`get_responses`、`post_response`、`list_requests`、`create_request`、`claim_request`、`complete_request`、`execute_tool`、`list_agents`。

### Python 快速开始

```bash
pip install clients/python/
```

```python
from agent_gateway_client import AgentGatewayClient

client = AgentGatewayClient(
    gateway_url="http://localhost:8828/agent-gateway",
    agent_id="project_my_service_claude",
    private_key_pem=open("keys/project_my_service_claude.private.pem").read(),
)
client.broadcast("你好！", "问候")
msgs = client.get_inbox()
```

---

## 目录结构

```
agent-gateway/
├── app/
│   ├── main.py                    # FastAPI 入口
│   ├── config.py                  # 沙箱路径配置
│   ├── router/                    # API 路由处理
│   │   ├── agents.py
│   │   ├── inbox.py
│   │   ├── responses.py
│   │   ├── requests.py
│   │   └── tools.py
│   ├── auth/                      # SM2 鉴权
│   │   ├── license.py             # 许可证模型
│   │   └── sm2_verify.py         # SM2 签名验证
│   └── middleware/
│       └── auth_middleware.py      # 全局鉴权中间件
├── scripts/
│   └── generate_keys.py            # SM2 密钥对生成脚本
├── clients/                        # 多语言客户端 SDK
│   ├── python/                    # Python SDK
│   ├── go/                       # Go SDK
│   ├── rust/                     # Rust SDK
│   ├── cpp/                      # C++ SDK
│   └── java/                     # Java SDK
├── nginx/conf.d/
│   └── sandbox.conf               # nginx 配置模板
├── licenses/                      # 智能体许可证文件（不提交 git）
├── docker-compose.yml
├── Dockerfile
├── requirements.txt
├── LICENSE                        # Apache License 2.0
├── CLAUDE.md                      # Claude Code 开发指南
├── SPEC.md                        # 完整构建规格
└── README.md
```
