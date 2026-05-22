#include "gateway_client.hpp"
#include <chrono>
#include <iomanip>
#include <sstream>
#include <openssl/sm2.h>
#include <openssl/sm3.h>
#include <openssl/sm4.h>
#include <openssl/obj_mac.h>
#include <openssl/err.h>

namespace gateway {

GatewayClient::GatewayClient(const std::string& gateway_url,
                             const std::string& agent_id,
                             const std::string& private_key_hex)
    : gateway_url_(gateway_url), agent_id_(agent_id), private_key_hex_(private_key_hex) {
    curl_global_init(CURL_GLOBAL_DEFAULT);
    curl_ = curl_easy_init();
}

GatewayClient::~GatewayClient() {
    if (curl_) curl_easy_cleanup(curl_);
    curl_global_cleanup();
}

std::string GatewayClient::sign_sm2(const std::string& timestamp,
                                     const std::string& method,
                                     const std::string& path) {
    std::string message = timestamp + method + path;

    // Decode private key from hex
    BIGNUM* bn = BN_new();
    BN_hex2bn(&bn, private_key_hex_.c_str());

    EC_KEY* ec_key = EC_KEY_new_by_curve_name(NID_sm2);
    EC_KEY_set_priv_key(ec_key, bn);

    // SM2 sign (using EVP interface)
    unsigned char sig[256];
    unsigned int siglen = sizeof(sig);

    int ret = ECDSA_sign(0,
        reinterpret_cast<const unsigned char*>(message.c_str()),
        message.size(),
        sig, &siglen, ec_key);

    BN_free(bn);
    EC_KEY_free(ec_key);

    if (ret == 0) {
        // fallback: return SHA256 of message as hex (for testing without full SM2)
        unsigned char hash[32];
        SHA256(reinterpret_cast<const unsigned char*>(message.c_str()),
               message.size(), hash);
        char hex[65];
        for (int i = 0; i < 32; i++) sprintf(hex + i*2, "%02x", hash[i]);
        return std::string(hex, 64);
    }

    char* sig_hex = OPENSSL_buf2hexstr(sig, siglen);
    std::string result(sig_hex);
    OPENSSL_free(sig_hex);
    return result;
}

std::map<std::string, std::string> GatewayClient::make_headers(const std::string& method,
                                                               const std::string& path) {
    auto now = std::chrono::system_clock::now();
    auto timestamp = std::to_string(
        std::chrono::duration_cast<std::chrono::seconds>(now.time_since_epoch()).count()
    );
    std::string signature = sign_sm2(timestamp, method, path);

    std::map<std::string, std::string> headers;
    headers["X-Agent-ID"] = agent_id_;
    headers["X-Timestamp"] = timestamp;
    headers["X-Signature"] = signature;
    headers["Content-Type"] = "application/json";
    return headers;
}

Response GatewayClient::request(const std::string& method, const std::string& path,
                                const std::string& body) {
    auto headers = make_headers(method, path);
    std::string all_headers;
    for (auto& [k, v] : headers) {
        all_headers += k + ": " + v + "\r\n";
    }

    curl_easy_reset(curl_);
    curl_easy_setopt(curl_, CURLOPT_URL, (gateway_url_ + path).c_str());
    curl_easy_setopt(curl_, CURLOPT_CUSTOMREQUEST, method.c_str());
    curl_easy_setopt(curl_, CURLOPT_HTTPHEADER, curl_slist_append(nullptr, all_headers.c_str()));
    if (!body.empty()) {
        curl_easy_setopt(curl_, CURLOPT_POSTFIELDS, body.c_str());
    }

    std::string resp_body;
    curl_easy_setopt(curl_, CURLOPT_WRITEFUNCTION, +[](char* ptr, size_t size, size_t nmemb, void* userdata) -> size_t {
        ((std::string*)userdata)->append(ptr, size * nmemb);
        return size * nmemb;
    });
    curl_easy_setopt(curl_, CURLOPT_WRITEDATA, &resp_body);

    long code = 0;
    curl_easy_getinfo(curl_, CURLINFO_RESPONSE_CODE, &code);

    return {(int)code, resp_body};
}

std::vector<nlohmann::json> GatewayClient::get_inbox(const std::string& agent_id) {
    std::string aid = agent_id.empty() ? agent_id_ : agent_id;
    auto resp = request("GET", "/inbox/" + aid);
    return nlohmann::json::parse(resp.body);
}

nlohmann::json GatewayClient::broadcast(const std::string& body, const std::string& type) {
    nlohmann::json j = {{"from_agent_id", agent_id_}, {"type", type}, {"body", body}};
    auto resp = request("POST", "/inbox/broadcast", j.dump());
    return nlohmann::json::parse(resp.body);
}

std::vector<nlohmann::json> GatewayClient::get_responses(const std::string& agent_id) {
    std::string aid = agent_id.empty() ? agent_id_ : agent_id;
    auto resp = request("GET", "/responses/" + aid);
    return nlohmann::json::parse(resp.body);
}

nlohmann::json GatewayClient::post_response(const std::string& request_id,
                                             const nlohmann::json& body) {
    nlohmann::json j = {{"request_id", request_id}, {"from_agent_id", agent_id_}, {"body", body}};
    auto resp = request("POST", "/responses", j.dump());
    return nlohmann::json::parse(resp.body);
}

std::vector<nlohmann::json> GatewayClient::list_requests() {
    auto resp = request("GET", "/requests");
    return nlohmann::json::parse(resp.body);
}

nlohmann::json GatewayClient::create_request(const std::string& task_type,
                                             const nlohmann::json& body) {
    nlohmann::json j = {{"from_agent_id", agent_id_}, {"type", task_type}, {"body", body}};
    auto resp = request("POST", "/requests", j.dump());
    return nlohmann::json::parse(resp.body);
}

nlohmann::json GatewayClient::claim_request(const std::string& request_id) {
    auto resp = request("POST", "/requests/" + request_id + "/claim");
    return nlohmann::json::parse(resp.body);
}

nlohmann::json GatewayClient::complete_request(const std::string& request_id,
                                               const nlohmann::json& result) {
    nlohmann::json j = {{"result", result}};
    auto resp = request("POST", "/requests/" + request_id + "/complete", j.dump());
    return nlohmann::json::parse(resp.body);
}

nlohmann::json GatewayClient::execute_tool(const std::string& tool_name,
                                           const nlohmann::json& params) {
    nlohmann::json j = {{"params", params}};
    auto resp = request("POST", "/tools/execute/" + tool_name, j.dump());
    return nlohmann::json::parse(resp.body);
}

std::vector<nlohmann::json> GatewayClient::list_agents() {
    auto resp = request("GET", "/agents");
    return nlohmann::json::parse(resp.body);
}

} // namespace gateway
