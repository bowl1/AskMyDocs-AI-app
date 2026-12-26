export type ConversationMessage = {
  role: "user" | "assistant";
  content: string;
  // Kept in this browser so an earlier answer can be reopened; never sent.
  sources?: Source[];
  checkedClaims?: number;
};
export type Source = {
  id: string;
  document_id: string;
  page: number;
  source: string;
  paragraph?: number;
  text: string;
  // Verified excerpts of `text`, tagged with the claim (0-based) they support.
  quotes?: { claim: number; text: string }[];
};
// `claim` is null when a source is opened directly rather than from a claim.
export type SourceSelection = { id: string; claim: number | null };
export type StoredDocument = {
  id: string;
  name: string;
  chunks: number;
  // Pages with text that looks like instructions to an AI; absent on old data.
  flagged_pages?: number[];
  // Scanned pages whose text was read with OCR; absent on old data.
  ocr_pages?: number[];
};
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
export type AnswerResult = {
  reply: string;
  sources: Source[];
  covered_chunks?: number;
};
export type Progress = { phase: string; current?: number; total?: number };
export type StreamEvent =
  | { kind: "status"; data: Progress }
  | { kind: "claim"; data: { text: string; sources: Source[] } };

async function checkResponse(res: Response): Promise<void> {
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
}

// SSE 帧可能跨越多个网络包和 UTF-8 字符，不能按每次 read 的结果直接解析 JSON。
export async function streamAnswer(
  path: "/write/stream" | "/summarize/stream",
  params: {
    intent?: string;
    style: string;
    language: string;
    history?: ConversationMessage[];
    document_ids: string[];
  },
  onEvent: (event: StreamEvent) => void,
  signal: AbortSignal,
): Promise<AnswerResult> {
  const token = await getToken();
  signal.throwIfAborted();
  const res = await fetch(`${API_BASE}${path}`, {
    method: "POST",
    signal,
    headers: { "Content-Type": "application/json", "X-Session-Token": token },
    body: JSON.stringify({
      ...params,
      history: params.history
        ?.slice(-12)
        .map((m) => ({ role: m.role, content: m.content.slice(0, 8000) })),
    }),
  });
  await checkResponse(res);
  if (!res.body) throw new Error("Streaming is unavailable in this browser.");
  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  try {
    while (true) {
      const { value, done } = await reader.read();
      buffer += decoder.decode(value, { stream: !done });
      buffer = buffer.replace(/\r\n/g, "\n");
      if (buffer.length > 1_000_000)
        throw new Error("The response was too large.");
      let boundary: number;
      while ((boundary = buffer.indexOf("\n\n")) !== -1) {
        const frame = buffer.slice(0, boundary);
        buffer = buffer.slice(boundary + 2);
        const lines = frame.split("\n");
        const kind = lines
          .find((line) => line.startsWith("event:"))
          ?.slice(6)
          .trim();
        const data = lines
          .filter((line) => line.startsWith("data:"))
          .map((line) => line.slice(5).trimStart())
          .join("\n");
        if (!data) continue;
        const payload = JSON.parse(data);
        if (kind === "error")
          throw new Error(payload.message || "The operation could not finish.");
        if (kind === "done") return payload as AnswerResult;
        if (kind === "status" || kind === "claim")
          onEvent({ kind, data: payload } as StreamEvent);
      }
      if (done)
        throw new Error(
          "The connection closed before the answer finished. Please try again.",
        );
    }
  } finally {
    await reader.cancel().catch(() => {});
    reader.releaseLock();
  }
}

export const SAMPLE_NAME = "gdpr-rights-sample.pdf";
export const SAMPLE_URL = `${API_BASE}/samples/gdpr.pdf`;

export async function getSamplePdf(): Promise<File> {
  const res = await fetch(SAMPLE_URL);
  if (!res.ok) throw new Error("The sample PDF is unavailable.");
  return new File([await res.blob()], SAMPLE_NAME, {
    type: "application/pdf",
  });
}

export async function uploadPdf(
  file: File,
  onProgress?: (percent: number) => void,
) {
  if (file.size > 10 * 1024 * 1024)
    throw new Error("Maximum PDF size is 10 MB.");
  const token = await getToken();
  return new Promise<StoredDocument & { duplicate: boolean }>(
    (resolve, reject) => {
      const body = new FormData();
      body.append("file", file);
      const xhr = new XMLHttpRequest();
      xhr.open("POST", `${API_BASE}/upload_pdf`);
      xhr.setRequestHeader("X-Session-Token", token);
      xhr.timeout = 300_000;
      xhr.upload.onprogress = (event) => {
        if (event.lengthComputable)
          onProgress?.(Math.round((event.loaded / event.total) * 100));
      };
      xhr.onerror = () =>
        reject(
          new Error(
            "Upload connection failed. Check your connection and try again.",
          ),
        );
      xhr.ontimeout = () =>
        reject(
          new Error(
            "Upload took too long. The server may still finish indexing; refresh the document list before retrying.",
          ),
        );
      xhr.onload = () => {
        let result;
        try {
          result = JSON.parse(xhr.responseText);
        } catch {
          reject(new Error("The upload returned an invalid response."));
          return;
        }
        if (xhr.status === 401) {
          localStorage.removeItem(SESSION_KEY);
          reject(
            new SessionExpiredError(
              "Your session expired. Reload to start a new session.",
            ),
          );
        } else if (xhr.status < 200 || xhr.status >= 300) {
          reject(
            new Error(
              typeof result.detail === "string"
                ? result.detail
                : "Upload could not finish.",
            ),
          );
        } else resolve(result);
      };
      xhr.send(body);
    },
  );
}
