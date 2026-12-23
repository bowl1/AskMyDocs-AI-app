export type ConversationMessage = {
  role: "user" | "assistant";
  content: string;
};
export type Source = {
  id: string;
  document_id: string;
  page: number;
  source: string;
  paragraph?: number;
  text: string;
};
export type StoredDocument = { id: string; name: string; chunks: number };
// Vite 在构建时替换环境变量，部署后修改容器环境不会改变已生成的前端代码。
const API_BASE = import.meta.env.VITE_API_URL ?? "http://localhost:8000";
const SESSION_KEY = "askmydocs-session";
// 并发首次请求复用同一个创建操作，避免产生多个令牌和互相覆盖的会话。
let sessionPromise: Promise<string> | undefined;

export class SessionExpiredError extends Error {}

async function getToken(): Promise<string> {
  const stored = localStorage.getItem(SESSION_KEY);
  if (stored) return stored;
  if (!sessionPromise) {
    sessionPromise = (async () => {
      const res = await fetch(`${API_BASE}/sessions`, { method: "POST" });
      if (!res.ok)
        throw new Error("Could not create session. Please try again later.");
      const data = await res.json();
      localStorage.setItem(SESSION_KEY, data.token);
      return data.token as string;
    })().finally(() => {
      sessionPromise = undefined;
    });
  }
  return sessionPromise;
}

// eslint-disable-next-line no-undef -- RequestInit is a DOM type checked by TypeScript.
async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const token = await getToken();
  const res = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers: { ...init?.headers, "X-Session-Token": token },
  });
  // 不自动用新令牌重放请求，以免把旧会话操作悄悄应用到新的空文档库。
  if (res.status === 401) {
    localStorage.removeItem(SESSION_KEY);
    throw new SessionExpiredError(
      "Your session expired. Reload to start a new session.",
    );
  }
  if (!res.ok) {
    const data = await res.json().catch(() => ({}));
    throw new Error(
      typeof data.detail === "string"
        ? data.detail
        : `Request failed (${res.status})`,
    );
  }
  return res.json();
}

export const listDocuments = () =>
  request<{ documents: StoredDocument[] }>("/documents");
export const deleteDocument = (id: string) =>
  request("/documents/" + encodeURIComponent(id), { method: "DELETE" });
export function writeDraft(params: {
  intent: string;
  style: string;
  language: string;
  history: ConversationMessage[];
  document_ids: string[];
}) {
  return request<{ reply: string; sources: Source[] }>("/write", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      ...params,
      // 与后端约束保持一致，控制历史消息数量及单条内容大小。
      history: params.history
        .slice(-12)
        .map((m) => ({ ...m, content: m.content.slice(0, 8000) })),
    }),
  });
}
export function uploadPdf(file: File) {
  // 客户端预检提供即时反馈；服务端仍独立校验大小和 PDF 格式。
  if (file.size > 10 * 1024 * 1024)
    return Promise.reject(new Error("Maximum PDF size is 10 MB."));
  const body = new FormData();
  body.append("file", file);
  return request<StoredDocument & { duplicate: boolean }>("/upload_pdf", {
    method: "POST",
    body,
  });
}
export function summarizeDocs(params: {
  style: string;
  language: string;
  document_ids: string[];
}) {
  return request<{ reply: string; covered_chunks: number }>("/summarize", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(params),
  });
}
