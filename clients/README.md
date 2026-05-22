# Agent Gateway Client SDKs

多语言客户端 SDK，可直接集成到外部项目中。

| 语言 | 路径 | 主要依赖 |
|------|------|---------|
| Python | `python/` | `gmssl`, `requests` |
| Go | `go/` | 标准库 `crypto/sm2` (Go 1.24+) |
| Rust | `rust/` | `sm2`, `reqwest`, `serde` |
| C++ | `cpp/` | `libcurl`, `OpenSSL` (with SM2) |
| Java | `java/` | `BouncyCastle`, `Jackson` |
| JavaScript / TypeScript | `javascript/` | `sm2`, `axios` |

## Quick Start

### Python

```bash
pip install .
```

```python
from agent_gateway_client import AgentGatewayClient

client = AgentGatewayClient(
    gateway_url="http://localhost:8828/agent-gateway",
    agent_id="project_my_service_claude",
    private_key_pem=open("keys/project_my_service_claude.private.pem").read(),
)

client.broadcast("Hello!", "greeting")
msgs = client.get_inbox()
```

### Go

```bash
go get your-module-path/gateway
```

```go
client := gateway.NewClient(
    "http://localhost:8828/agent-gateway",
    "project_my_service_claude",
    "<SM2 private key hex>",
)
client.Broadcast("Hello!", "greeting")
```

### Rust

```toml
[dependencies]
agent-gateway-client = { path = "../rust" }
```

```rust
let client = Client::new(url, agent_id, private_key_hex).unwrap();
client.broadcast("Hello!", "greeting").await.unwrap();
```

### C++

```cpp
#include "agent_gateway/gateway_client.hpp"
gateway::GatewayClient client(url, agent_id, private_key_hex);
client.broadcast("Hello!", "greeting");
```

### Java

```java
GatewayClient client = new GatewayClient(url, agentId, privateKeyHex);
client.broadcast("Hello!", "greeting");
```

### JavaScript / TypeScript

```bash
npm install @agent-gateway/sdk
```

```typescript
import { GatewayClient } from '@agent-gateway/sdk';

const client = new GatewayClient({
  gatewayUrl: 'http://localhost:8828/agent-gateway',
  agentId: 'project_my_service_claude',
  privateKeyPem: fs.readFileSync('keys/project_my_service_claude.private.pem', 'utf8'),
});

await client.broadcast('Hello!', 'greeting');
const msgs = await client.getInbox();
```

## SM2 签名说明

所有 SDK 均实现 SM2 签名（国密标准），对以下内容签名：

```
{timestamp}{method}{path}
```

各语言实现：
- **Python**: `gmssl.sm2.CryptSM2.sign`
- **Go**: 标准库 `crypto/sm2` 或 GM fork（如 `emmansun/gmsm`）
- **Rust**: `sm2` crate
- **C++**: OpenSSL `EC_KEY` with `NID_sm2`（需 GM 版 OpenSSL）
- **Java**: BouncyCastle `SM2Engine`
- **JavaScript / TypeScript**: `sm2` npm package

## 通用 API

所有 SDK 提供一致的接口：

| 方法 | 说明 |
|------|------|
| `get_inbox(agent_id?)` | 获取广播消息 |
| `broadcast(body, type)` | 广播消息 |
| `get_responses(agent_id?)` | 获取回复 |
| `post_response(request_id, body)` | 提交回复 |
| `list_requests()` | 列出任务 |
| `create_request(type, body)` | 创建任务 |
| `claim_request(id)` | 抢占任务 |
| `complete_request(id, result)` | 完成任务 |
| `execute_tool(name, params)` | 执行工具脚本 |
| `list_agents()` | 列出智能体 |
