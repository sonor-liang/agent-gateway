#pragma once

#include <string>
#include <vector>
#include <map>
#include <functional>
#include <memory>
#include <curl/curl.h>

namespace gateway {

struct Response {
    int code;
    std::string body;
};

class GatewayClient {
public:
    GatewayClient(const std::string& gateway_url,
                  const std::string& agent_id,
                  const std::string& private_key_hex);

    ~GatewayClient();

    // ---- Inbox ----
    std::vector<nlohmann::json> get_inbox(const std::string& agent_id = "");
    nlohmann::json broadcast(const std::string& body, const std::string& type = "broadcast");

    // ---- Responses ----
    std::vector<nlohmann::json> get_responses(const std::string& agent_id = "");
    nlohmann::json post_response(const std::string& request_id, const nlohmann::json& body);

    // ---- Requests ----
    std::vector<nlohmann::json> list_requests();
    nlohmann::json create_request(const std::string& task_type, const nlohmann::json& body);
    nlohmann::json claim_request(const std::string& request_id);
    nlohmann::json complete_request(const std::string& request_id, const nlohmann::json& result);

    // ---- Tools ----
    nlohmann::json execute_tool(const std::string& tool_name, const nlohmann::json& params);

    // ---- Agents ----
    std::vector<nlohmann::json> list_agents();

private:
    std::string gateway_url_;
    std::string agent_id_;
    std::string private_key_hex_;
    CURL* curl_;

    std::string sign_sm2(const std::string& timestamp, const std::string& method, const std::string& path);
    std::map<std::string, std::string> make_headers(const std::string& method, const std::string& path);
    Response request(const std::string& method, const std::string& path,
                     const std::string& body = "");
};

} // namespace gateway
