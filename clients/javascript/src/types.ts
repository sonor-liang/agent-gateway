export interface BroadcastRequest {
  from_agent_id: string;
  type: string;
  body: string;
}

export interface PostResponseRequest {
  request_id: string;
  from_agent_id: string;
  body: object;
}

export interface CreateRequest {
  from_agent_id: string;
  type: string;
  body: object;
}

export interface ClaimRequest {}

export interface CompleteRequest {
  result: object;
}

export interface ExecuteToolRequest {
  params?: Record<string, unknown>;
}

export interface InboxMessage {
  from_agent_id: string;
  type: string;
  body: string;
  timestamp: string;
}

export interface AgentInfo {
  agent_id: string;
  name?: string;
  capabilities?: string[];
  last_seen?: string;
}

export interface TaskRequest {
  id: string;
  from_agent_id: string;
  type: string;
  body: object;
  status?: string;
  created_at?: string;
}

export interface TaskResponse {
  id: string;
  request_id: string;
  from_agent_id: string;
  body: object;
  created_at?: string;
}

export interface ApiResponse<T = unknown> {
  data?: T;
  error?: string;
  message?: string;
}
