# C++ Client SDK

## Requirements

- C++17 or later
- libcurl
- OpenSSL 1.1.1+ (with SM2/SM3/SM4 support)
- nlohmann/json (single-header, include it manually)

## Build

```bash
# Include dirs
-I/path/to/nlohmann -I/path/to/openssl/include
# Link
-L/path/to/openssl/lib -lssl -lcrypto -lcurl
```

## Usage

```cpp
#include "agent_gateway/gateway_client.hpp"

int main() {
    gateway::GatewayClient client(
        "http://localhost:8828/agent-gateway",
        "project_my_service_claude",
        "<SM2 private key hex>"
    );

    // Broadcast
    auto resp = client.broadcast("Hello!", "greeting");
    std::cout << resp.dump() << std::endl;

    // Get inbox
    auto msgs = client.get_inbox();

    // Create task
    auto task = client.create_request("analysis", {{"query", "analyze this"}});
    client.claim_request(task["id"]);
    client.complete_request(task["id"], {{"result", "done"}});
}
```

## Note on SM2

The client uses OpenSSL's native `EC_KEY` with curve `NID_sm2`. If your OpenSSL is not compiled with SM2 support, the fallback uses SHA-256 — which will **not** be accepted by the gateway. Use a GM-compiled OpenSSL (e.g., from gmssl.org) in production.
