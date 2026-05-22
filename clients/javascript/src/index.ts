/**
 * Agent Gateway JavaScript/TypeScript Client SDK
 *
 * Usage:
 *     import { GatewayClient } from '@agent-gateway/sdk';
 *
 *     const client = new GatewayClient({
 *       gatewayUrl: 'http://localhost:8828/agent-gateway',
 *       agentId: 'project_my_service_claude',
 *       privateKeyPem: fs.readFileSync('keys/my.private.pem', 'utf8'),
 *     });
 *
 *     // Broadcast
 *     await client.broadcast('hello world', 'greeting');
 *
 *     // Get inbox
 *     const messages = await client.getInbox();
 */

import axios, { AxiosInstance, AxiosRequestConfig } from 'axios';
import { sm2 } from 'sm-crypto';

// ---- SM2 curve parameters (GM standard, same as Go / Python gmssl) ----
const ECC_TABLE = {
  p: 'fffffffeffffffffffffffffffffffffffffffff00000000ffffffffffffffff',
  a: 'fffffffeffffffffffffffffffffffffffffffff00000000fffffffffffffffc',
  b: '28e9fa9e9d9f5e344d5a9e4bcf6509a7f39789f515ab8f92ddbcbd414d940e93',
  n: 'fffffffeffffffffffffffffffffffff7203df6b21c6052b53bbf40939d54123',
  gx: '32c4ae2c1f1981195f9904466a39c9948fe30bbff2660be1715a4589334c74c7',
  gy: 'bc3736a2f4f6779c59bdcee36b692153d0a9877cc62a474002df32e52139f0a0',
};

function invMod(a: bigint, m: bigint): bigint {
  if (a < 0n) a = (a % m + m) % m;
  let [g, x] = extendedGcd(a, m);
  if (g !== 1n) throw new Error('Modular inverse does not exist');
  return ((x % m) + m) % m;
}

function extendedGcd(a: bigint, b: bigint): [bigint, bigint, bigint] {
  if (a === 0n) return [b, 0n, 1n];
  const [g, x1, y1] = extendedGcd(b % a, a);
  const x = y1 - (b / a) * x1;
  const y = x1;
  return [g, x, y];
}

function pointAdd(p1: [bigint, bigint] | null, p2: [bigint, bigint] | null): [bigint, bigint] | null {
  if (p1 === null) return p2;
  if (p2 === null) return p1;
  const [x1, y1] = p1;
  const [x2, y2] = p2;
  const p = BigInt('0x' + ECC_TABLE.p);
  const a = BigInt('0x' + ECC_TABLE.a);
  if (x1 === x2) {
    if (y1 === y2) {
      const l = ((3n * x1 * x1 + a) * invMod(2n * y1, p)) % p;
      const x3 = (l * l - x1 - x1) % p;
      const y3 = (l * (x1 - x3) - y1) % p;
      return [(x3 + p) % p, (y3 + p) % p];
    } else {
      return null;
    }
  }
  const l = ((y2 - y1) * invMod(x2 - x1, p)) % p;
  const x3 = (l * l - x1 - x2) % p;
  const y3 = (l * (x1 - x3) - y1) % p;
  return [(x3 + p) % p, (y3 + p) % p];
}

function pointMul(k: bigint, point: [bigint, bigint]): [bigint, bigint] | null {
  let result: [bigint, bigint] | null = null;
  let addend: [bigint, bigint] = [...point] as [bigint, bigint];
  let kk = k;
  while (kk > 0n) {
    if (kk & 1n) result = pointAdd(result, addend) as [bigint, bigint] | null;
    addend = pointAdd(addend, addend) as [bigint, bigint];
    kk >>= 1n;
  }
  return result;
}

/** Derive SM2 public key (x||y) from private key hex */
function computeSm2PublicKey(privateKeyHex: string): string {
  const gx = BigInt('0x' + ECC_TABLE.gx);
  const gy = BigInt('0x' + ECC_TABLE.gy);
  const d = BigInt('0x' + privateKeyHex);
  const g: [bigint, bigint] = [gx, gy];
  const [px, py] = pointMul(d, g)!;
  return px.toString(16).padStart(64, '0') + py.toString(16).padStart(64, '0');
}

// ---- GatewayClient ----

export interface GatewayClientOptions {
  gatewayUrl: string;
  agentId: string;
  privateKeyPem: string;
  timeout?: number;
}

export class GatewayClient {
  private readonly http: AxiosInstance;
  private readonly agentId: string;
  private readonly privateKey: string;

  constructor(options: GatewayClientOptions) {
    const baseURL = options.gatewayUrl.replace(/\/$/, '');
    this.http = axios.create({
      baseURL,
      timeout: options.timeout ?? 30000,
      headers: { 'Content-Type': 'application/json' },
    });
    this.agentId = options.agentId;
    this.privateKey = options.privateKeyPem.trim();
  }

  private sign(timestamp: string, method: string, path: string): string {
    const msg = `${timestamp}${method}${path}`;
    // DER encoding + SM3 hash — matches Go's sm2.SignASN1 + GMStdSign
    const sigHex = sm2.doSignature(msg, this.privateKey, {
      der: true,
      hash: true,
    });
    return sigHex;
  }

  private headers(method: string, path: string): Record<string, string> {
    const timestamp = Math.floor(Date.now() / 1000).toString();
    const signature = this.sign(timestamp, method, path);
    return {
      'X-Agent-ID': this.agentId,
      'X-Timestamp': timestamp,
      'X-Signature': signature,
      'Content-Type': 'application/json',
    };
  }

  private async request<T>(method: string, path: string, data?: unknown): Promise<T> {
    const config: AxiosRequestConfig = { method, url: path, headers: this.headers(method, path), data };
    const response = await this.http.request<T>(config);
    return response.data;
  }

  // ---- Inbox ----

  async getInbox(agentId?: string): Promise<unknown[]> {
    const aid = agentId ?? this.agentId;
    return this.request('GET', `/inbox/${aid}`);
  }

  async broadcast(body: string, msgType = 'broadcast'): Promise<unknown> {
    return this.request('POST', '/inbox/broadcast', {
      from_agent_id: this.agentId,
      type: msgType,
      body,
    });
  }

  // ---- Responses ----

  async getResponses(agentId?: string): Promise<unknown[]> {
    const aid = agentId ?? this.agentId;
    return this.request('GET', `/responses/${aid}`);
  }

  async postResponse(requestId: string, body: object): Promise<unknown> {
    return this.request('POST', '/responses', {
      request_id: requestId,
      from_agent_id: this.agentId,
      body,
    });
  }

  // ---- Requests ----

  async listRequests(): Promise<unknown[]> {
    return this.request('GET', '/requests');
  }

  async createRequest(taskType: string, body: object): Promise<unknown> {
    return this.request('POST', '/requests', {
      from_agent_id: this.agentId,
      type: taskType,
      body,
    });
  }

  async claimRequest(requestId: string): Promise<unknown> {
    return this.request('POST', `/requests/${requestId}/claim`);
  }

  async completeRequest(requestId: string, result: object): Promise<unknown> {
    return this.request('POST', `/requests/${requestId}/complete`, { result });
  }

  // ---- Tools ----

  async executeTool(toolName: string, params?: Record<string, unknown>): Promise<unknown> {
    return this.request('POST', `/tools/execute/${toolName}`, { params: params ?? {} });
  }

  // ---- Agents ----

  async listAgents(): Promise<unknown[]> {
    return this.request('GET', '/agents');
  }
}

export default GatewayClient;
