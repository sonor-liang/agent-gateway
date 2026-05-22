package gateway

import (
	"bytes"
	"encoding/json"
	"fmt"
	"io"
	"net/http"
	"strconv"
	"strings"
	"time"
)

// Client is the Agent Gateway HTTP client
type Client struct {
	GatewayURL  string
	AgentID     string
	PrivateKey  string
	HTTPClient  *http.Client
}

// NewClient creates a new Agent Gateway client
func NewClient(gatewayURL, agentID, privateKey string) *Client {
	return &Client{
		GatewayURL: strings.TrimSuffix(gatewayURL, "/"),
		AgentID:    agentID,
		PrivateKey: privateKey,
		HTTPClient: &http.Client{Timeout: 30 * time.Second},
	}
}

func (c *Client) sign(timestamp, method, path string) (string, error) {
	msg := timestamp + method + path
	return GMStdSign(c.PrivateKey, msg, "")
}

func (c *Client) do(method, path string, body, result interface{}) error {
	timestamp := strconv.FormatInt(time.Now().Unix(), 10)
	sig, err := c.sign(timestamp, method, path)
	if err != nil {
		return fmt.Errorf("sign failed: %w", err)
	}

	headers := map[string]string{
		"X-Agent-ID":    c.AgentID,
		"X-Timestamp":   timestamp,
		"X-Signature":   sig,
		"Content-Type":  "application/json",
	}

	var reqBody io.Reader
	if body != nil {
		data, _ := json.Marshal(body)
		reqBody = bytes.NewReader(data)
	}

	req, err := http.NewRequest(method, c.GatewayURL+path, reqBody)
	if err != nil {
		return err
	}
	for k, v := range headers {
		req.Header.Set(k, v)
	}

	resp, err := c.HTTPClient.Do(req)
	if err != nil {
		return err
	}
	defer resp.Body.Close()

	if resp.StatusCode >= 400 {
		bodyBytes, _ := io.ReadAll(resp.Body)
		return fmt.Errorf("HTTP %d: %s", resp.StatusCode, string(bodyBytes))
	}

	if result != nil {
		return json.NewDecoder(resp.Body).Decode(result)
	}
	return nil
}

// --- Inbox ---

type Message struct {
	ID        string `json:"id"`
	From     string `json:"from"`
	To       string `json:"to,omitempty"`
	Type     string `json:"type"`
	Body     string `json:"body"`
	Timestamp string `json:"timestamp"`
}

func (c *Client) GetInbox(agentID string) ([]Message, error) {
	if agentID == "" {
		agentID = c.AgentID
	}
	var result []Message
	return result, c.do("GET", fmt.Sprintf("/inbox/%s", agentID), nil, &result)
}

type BroadcastRequest struct {
	FromAgentID string `json:"from_agent_id"`
	Type        string `json:"type"`
	Body        string `json:"body"`
}

func (c *Client) Broadcast(body, msgType string) error {
	req := BroadcastRequest{FromAgentID: c.AgentID, Type: msgType, Body: body}
	return c.do("POST", "/inbox/broadcast", req, nil)
}

// --- Responses ---

func (c *Client) GetResponses(agentID string) ([]Message, error) {
	if agentID == "" {
		agentID = c.AgentID
	}
	var result []Message
	return result, c.do("GET", fmt.Sprintf("/responses/%s", agentID), nil, &result)
}

type PostResponseRequest struct {
	RequestID   string `json:"request_id"`
	FromAgentID string `json:"from_agent_id"`
	Body        any    `json:"body"`
}

func (c *Client) PostResponse(requestID string, body any) error {
	req := PostResponseRequest{RequestID: requestID, FromAgentID: c.AgentID, Body: body}
	return c.do("POST", "/responses", req, nil)
}

// --- Requests ---

type TaskRequest struct {
	ID        string `json:"id"`
	From     string `json:"from"`
	Type     string `json:"type"`
	Body     any    `json:"body"`
	Status   string `json:"status"`
	Timestamp string `json:"timestamp"`
}

func (c *Client) ListRequests() ([]TaskRequest, error) {
	var result []TaskRequest
	return result, c.do("GET", "/requests", nil, &result)
}

type CreateRequestInput struct {
	FromAgentID string `json:"from_agent_id"`
	Type        string `json:"type"`
	Body        any    `json:"body"`
}

type CreateRequestOutput struct {
	ID     string `json:"id"`
	Status string `json:"status"`
}

func (c *Client) CreateRequest(taskType string, body any) (*CreateRequestOutput, error) {
	req := CreateRequestInput{FromAgentID: c.AgentID, Type: taskType, Body: body}
	var result CreateRequestOutput
	return &result, c.do("POST", "/requests", req, &result)
}

func (c *Client) ClaimRequest(requestID string) error {
	return c.do("POST", fmt.Sprintf("/requests/%s/claim", requestID), nil, nil)
}

func (c *Client) CompleteRequest(requestID string, resultBody any) error {
	return c.do("POST", fmt.Sprintf("/requests/%s/complete", requestID), map[string]any{"result": resultBody}, nil)
}

// --- Tools ---

type ToolRequest struct {
	Params map[string]any `json:"params"`
}

func (c *Client) ExecuteTool(toolName string, params map[string]any) (map[string]any, error) {
	var result map[string]any
	return result, c.do("POST", fmt.Sprintf("/tools/execute/%s", toolName), ToolRequest{Params: params}, &result)
}

// --- Agents ---

type AgentInfo struct {
	AgentID     string   `json:"agent_id"`
	Capabilities []string `json:"capabilities"`
	Status      string   `json:"status"`
}

func (c *Client) ListAgents() ([]AgentInfo, error) {
	var result []AgentInfo
	return result, c.do("GET", "/agents", nil, &result)
}
