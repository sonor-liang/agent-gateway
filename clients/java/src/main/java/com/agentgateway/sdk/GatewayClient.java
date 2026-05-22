package com.agentgateway.sdk;

import java.io.*;
import java.net.HttpURLConnection;
import java.net.URL;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Paths;
import java.security.*;
import java.time.Instant;
import java.util.*;

import org.bouncycastle.asn1.gm.GMNamedCurves;
import org.bouncycastle.asn1.x9.X9ECParameters;
import org.bouncycastle.crypto.*;
import org.bouncycastle.crypto.engines.SM2Engine;
import org.bouncycastle.crypto.params.*;
import org.bouncycastle.jce.provider.BouncyCastleProvider;
import org.bouncycastle.util.encoders.Hex;

public class GatewayClient {
    static { Security.addProvider(new BouncyCastleProvider()); }

    private final String gatewayUrl;
    private final String agentId;
    private final byte[] privateKey;

    public GatewayClient(String gatewayUrl, String agentId, String privateKeyHex) {
        this.gatewayUrl = gatewayUrl.replaceAll("/$", "");
        this.agentId = agentId;
        this.privateKey = Hex.decode(privateKeyHex);
    }

    public static GatewayClient fromPem(String gatewayUrl, String agentId, String pemFilePath)
            throws IOException {
        String hex = Files.readString(Paths.get(pemFilePath)).trim();
        return new GatewayClient(gatewayUrl, agentId, hex);
    }

    private String sign(String timestamp, String method, String path) throws Exception {
        String message = timestamp + method + path;
        byte[] messageBytes = message.getBytes(StandardCharsets.UTF_8);

        // SM2 signature using BouncyCastle
        X9ECParameters ecParams = GMNamedCurves.getByName("sm2p256v1");
        ECDomainParameters domainParams = new ECDomainParameters(
                ecParams.getCurve(), ecParams.getG(), ecParams.getN(), ecParams.getH());

        // Create private key parameters
        ECPrivateKeyParameters privKey = new ECPrivateKeyParameters(
                new BigInteger(1, privateKey), domainParams);

        SM2Engine engine = new SM2Engine();
        engine.init(true, new ParametersWithRandom(privKey, new SecureRandom()));

        byte[] sig = engine.generateSignature(messageBytes);
        return Hex.toHexString(sig);
    }

    private Map<String, String> headers(String method, String path) throws Exception {
        String timestamp = String.valueOf(Instant.now().getEpochSecond());
        String signature = sign(timestamp, method, path);
        Map<String, String> h = new HashMap<>();
        h.put("X-Agent-ID", agentId);
        h.put("X-Timestamp", timestamp);
        h.put("X-Signature", signature);
        h.put("Content-Type", "application/json");
        return h;
    }

    private String post(String path, String body) throws Exception {
        return request("POST", path, body);
    }

    private String get(String path) throws Exception {
        return request("GET", path, null);
    }

    private String request(String method, String path, String body) throws Exception {
        URL url = new URL(gatewayUrl + path);
        HttpURLConnection conn = (HttpURLConnection) url.openConnection();
        conn.setRequestMethod(method);
        conn.setConnectTimeout(30000);
        conn.setReadTimeout(30000);

        Map<String, String> h = headers(method, path);
        for (Map.Entry<String, String> e : h.entrySet()) {
            conn.setRequestProperty(e.getKey(), e.getValue());
        }

        if (body != null && !body.isEmpty()) {
            conn.setDoOutput(true);
            try (OutputStream os = conn.getOutputStream()) {
                os.write(body.getBytes(StandardCharsets.UTF_8));
            }
        }

        int code = conn.getResponseCode();
        InputStream is = (code >= 400) ? conn.getErrorStream() : conn.getInputStream();
        String resp = new String(is.readAllBytes(), StandardCharsets.UTF_8);
        if (code >= 400) {
            throw new RuntimeException("HTTP " + code + ": " + resp);
        }
        return resp;
    }

    private static String toJson(Object o) {
        try { return new com.fasterxml.jackson.databind.ObjectMapper().writeValueAsString(o); }
        catch (Exception e) { throw new RuntimeException(e); }
    }

    @SuppressWarnings("unchecked")
    private <T> T parse(String json, Class<T> cls) {
        try { return new com.fasterxml.jackson.databind.ObjectMapper().readValue(json, cls); }
        catch (Exception e) { throw new RuntimeException(e); }
    }

    // ---- Inbox ----

    public List<Map<String, Object>> getInbox(String agentId) throws Exception {
        String aid = (agentId == null || agentId.isEmpty()) ? agentId : agentId;
        String resp = get("/inbox/" + aid);
        return parse(resp, List.class);
    }

    public Map<String, Object> broadcast(String body, String type) throws Exception {
        Map<String, Object> req = new HashMap<>();
        req.put("from_agent_id", agentId);
        req.put("type", type != null ? type : "broadcast");
        req.put("body", body);
        return parse(post("/inbox/broadcast", toJson(req)), Map.class);
    }

    // ---- Responses ----

    public List<Map<String, Object>> getResponses(String agentId) throws Exception {
        String aid = (agentId == null || agentId.isEmpty()) ? agentId : agentId;
        return parse(get("/responses/" + aid), List.class);
    }

    public Map<String, Object> postResponse(String requestId, Object body) throws Exception {
        Map<String, Object> req = new HashMap<>();
        req.put("request_id", requestId);
        req.put("from_agent_id", agentId);
        req.put("body", body);
        return parse(post("/responses", toJson(req)), Map.class);
    }

    // ---- Requests ----

    public List<Map<String, Object>> listRequests() throws Exception {
        return parse(get("/requests"), List.class);
    }

    public Map<String, Object> createRequest(String taskType, Object body) throws Exception {
        Map<String, Object> req = new HashMap<>();
        req.put("from_agent_id", agentId);
        req.put("type", taskType);
        req.put("body", body);
        return parse(post("/requests", toJson(req)), Map.class);
    }

    public Map<String, Object> claimRequest(String requestId) throws Exception {
        return parse(post("/requests/" + requestId + "/claim", ""), Map.class);
    }

    public Map<String, Object> completeRequest(String requestId, Object result) throws Exception {
        Map<String, Object> req = new HashMap<>();
        req.put("result", result);
        return parse(post("/requests/" + requestId + "/complete", toJson(req)), Map.class);
    }

    // ---- Tools ----

    public Map<String, Object> executeTool(String toolName, Map<String, Object> params) throws Exception {
        Map<String, Object> req = new HashMap<>();
        req.put("params", params != null ? params : new HashMap<>());
        return parse(post("/tools/execute/" + toolName, toJson(req)), Map.class);
    }

    // ---- Agents ----

    public List<Map<String, Object>> listAgents() throws Exception {
        return parse(get("/agents"), List.class);
    }
}
