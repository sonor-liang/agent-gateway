//! Agent Gateway Rust Client SDK

use reqwest::Client;
use serde::{Deserialize, Serialize};
use sm2::{AffinePoint, SecretKey};
use std::str::FromStr;
use thiserror::Error;

#[derive(Error, Debug)]
pub enum GatewayError {
    #[error("HTTP error: {0}")]
    Http(#[from] reqwest::Error),
    #[error("Sign error: {0}")]
    Sign(String),
    #[error("Server error: {0}")]
    Server(String),
}

#[derive(Clone)]
pub struct Client {
    gateway_url: String,
    agent_id: String,
    private_key: SecretKey,
    http: Client,
}

impl Client {
    /// Create a new client
    pub fn new(gateway_url: &str, agent_id: &str, private_key_hex: &str) -> Result<Self, GatewayError> {
        let key_bytes = hex::decode(private_key_hex)
            .map_err(|e| GatewayError::Sign(format!("invalid hex: {}", e)))?;
        let sk = SecretKey::from_bytes(&key_bytes)
            .map_err(|e| GatewayError::Sign(format!("invalid key: {}", e)))?;

        Ok(Self {
            gateway_url: gateway_url.trim_end_matches('/').to_string(),
            agent_id: agent_id.to_string(),
            private_key: sk,
            http: Client::builder().timeout(std::time::Duration::from_secs(30)).build()
                .map_err(|e| GatewayError::Http(e))?,
        })
    }

    fn sign(&self, timestamp: &str, method: &str, path: &str) -> String {
        let msg = format!("{}{}{}", timestamp, method, path);
        // SM2 sign (uses sm2 crate's sign method)
        // Note: The actual sign depends on sm2 crate API
        // For GM-style, use sm2::sign_hash with proper digest
        let msg_bytes = msg.as_bytes();
        let sig = self.private_key.sign(msg_bytes, &[]).to_bytes();
        hex::encode(sig)
    }

    fn headers(&self, method: &str, path: &str) -> std::collections::HashMap<String, String> {
        let timestamp = time::OffsetDateTime::now_utc().unix().to_string();
        let signature = self.sign(&timestamp, method, path);
        let mut h = std::collections::HashMap::new();
        h.insert("X-Agent-ID".to_string(), self.agent_id.clone());
        h.insert("X-Timestamp".to_string(), timestamp);
        h.insert("X-Signature".to_string(), signature);
        h.insert("Content-Type".to_string(), "application/json".to_string());
        h
    }

    async fn request<T: for<'de> Deserialize<'de>>(
        &self, method: &str, path: &str, body: Option<impl Serialize>,
    ) -> Result<T, GatewayError> {
        let timestamp = time::OffsetDateTime::now_utc().unix().to_string();
        let signature = self.sign(&timestamp, method, path);

        let url = format!("{}{}", self.gateway_url, path);
        let mut req = self.http.request(
            reqwest::Method::from_str(method).unwrap(),
            &url,
        );
        req = req.header("X-Agent-ID", &self.agent_id);
        req = req.header("X-Timestamp", &timestamp);
        req = req.header("X-Signature", &signature);
        req = req.header("Content-Type", "application/json");

        if let Some(b) = body {
            req = req.json(&b);
        }

        let resp = req.send().await?;
        if resp.status().is_server_error() || resp.status().is_client_error() {
            let body = resp.text().await?;
            return Err(GatewayError::Server(format!("HTTP {}: {}", resp.status(), body)));
        }
        let result = resp.json().await?;
        Ok(result)
    }

    // ---- Inbox ----

    pub async fn get_inbox(&self, agent_id: Option<&str>) -> Result<Vec<serde_json::Value>, GatewayError> {
        let path = format!("/inbox/{}", agent_id.unwrap_or(&self.agent_id));
        self.request("GET", &path, None::<()>).await
    }

    pub async fn broadcast(&self, body: &str, msg_type: &str) -> Result<serde_json::Value, GatewayError> {
        #[derive(Serialize)]
        struct BroadcastReq { from_agent_id: String, r#type: String, body: String }
        self.request("POST", "/inbox/broadcast", Some(BroadcastReq {
            from_agent_id: self.agent_id.clone(),
            r#type: msg_type.to_string(),
            body: body.to_string(),
        })).await
    }

    // ---- Responses ----

    pub async fn get_responses(&self, agent_id: Option<&str>) -> Result<Vec<serde_json::Value>, GatewayError> {
        let path = format!("/responses/{}", agent_id.unwrap_or(&self.agent_id));
        self.request("GET", &path, None::<()>).await
    }

    pub async fn post_response(&self, request_id: &str, body: serde_json::Value) -> Result<serde_json::Value, GatewayError> {
        #[derive(Serialize)]
        struct Req { request_id: String, from_agent_id: String, body: serde_json::Value }
        self.request("POST", "/responses", Some(Req {
            request_id: request_id.to_string(),
            from_agent_id: self.agent_id.clone(),
            body,
        })).await
    }

    // ---- Requests ----

    pub async fn list_requests(&self) -> Result<Vec<serde_json::Value>, GatewayError> {
        self.request("GET", "/requests", None::<()>).await
    }

    pub async fn create_request(&self, task_type: &str, body: serde_json::Value) -> Result<serde_json::Value, GatewayError> {
        #[derive(Serialize)]
        struct Req { from_agent_id: String, r#type: String, body: serde_json::Value }
        self.request("POST", "/requests", Some(Req {
            from_agent_id: self.agent_id.clone(),
            r#type: task_type.to_string(),
            body,
        })).await
    }

    pub async fn claim_request(&self, request_id: &str) -> Result<serde_json::Value, GatewayError> {
        self.request("POST", &format!("/requests/{}/claim", request_id), None::<()>).await
    }

    pub async fn complete_request(&self, request_id: &str, result: serde_json::Value) -> Result<serde_json::Value, GatewayError> {
        #[derive(Serialize)]
        struct Req { result: serde_json::Value }
        self.request("POST", &format!("/requests/{}/complete", request_id), Some(Req { result })).await
    }

    // ---- Tools ----

    pub async fn execute_tool(&self, tool_name: &str, params: serde_json::Value) -> Result<serde_json::Value, GatewayError> {
        #[derive(Serialize)]
        struct Req { params: serde_json::Value }
        self.request("POST", &format!("/tools/execute/{}", tool_name), Some(Req { params })).await
    }

    // ---- Agents ----

    pub async fn list_agents(&self) -> Result<Vec<serde_json::Value>, GatewayError> {
        self.request("GET", "/agents", None::<()>).await
    }
}
