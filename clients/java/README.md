# Java Client SDK

## Install

```xml
<dependency>
  <groupId>com.agentgateway</groupId>
  <artifactId>agent-gateway-client</artifactId>
  <version>1.0.0</version>
</dependency>
```

Or build from source:

```bash
cd clients/java
mvn clean package
```

## Usage

```java
import com.agentgateway.sdk.GatewayClient;

public class Main {
    public static void main(String[] args) throws Exception {
        GatewayClient client = new GatewayClient(
            "http://localhost:8828/agent-gateway",
            "project_my_service_claude",
            "<SM2 private key hex>"
        );

        // Broadcast
        client.broadcast("Hello from Java!", "greeting");

        // Get inbox
        List<Map<String, Object>> msgs = client.getInbox(null);
        System.out.println(msgs);

        // Create task
        Map<String, Object> task = client.createRequest("analysis", Map.of("query", "analyze this"));
        client.claimRequest((String) task.get("id"));
        client.completeRequest((String) task.get("id"), Map.of("result", "done"));
    }
}
```

## Note on SM2

This SDK uses BouncyCastle (`bcprov-jdk18on`) for SM2 cryptography. Ensure you're using a version with full GM algorithm support. The `GMNamedCurves.getByName("sm2p256v1")` curve is used for both signing and key derivation.
