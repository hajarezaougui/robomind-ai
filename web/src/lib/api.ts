import type { ActivityEvent, AppSettings, Conversation, ConversationSummary, Doc, Stats, StreamEvent, UploadResult } from "./types";

const BASE = (import.meta.env.VITE_API_URL as string | undefined) ?? "";
const KEY = "rm.access";

export class ApiError extends Error {
  constructor(message: string, public status = 0) { super(message); }
}

export const getAccessCode = () => { try { return localStorage.getItem(KEY) ?? ""; } catch { return ""; } };
export const setAccessCode = (c: string) => { try { c ? localStorage.setItem(KEY, c) : localStorage.removeItem(KEY); } catch { /* storage unavailable */ } };
const headers = (extra: Record<string, string> = {}) => ({ ...(getAccessCode() ? { "X-Access-Code": getAccessCode() } : {}), ...extra });

export const NETWORK_MESSAGE = "We can't reach the server right now. Check your connection and try again.";

async function toError(r: Response): Promise<ApiError> {
  let msg = "Something went wrong. Please try again.";
  try { const j = await r.json(); if (typeof j.detail === "string") msg = j.detail; } catch { /* non-JSON body: keep generic message */ }
  if (r.status === 401) window.dispatchEvent(new Event("rm:auth-required"));
  return new ApiError(msg, r.status);
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  let r: Response;
  try {
    r = await fetch(BASE + path, { ...init, headers: headers({ ...(init.body && !(init.body instanceof FormData) ? { "Content-Type": "application/json" } : {}), ...(init.headers as Record<string, string> | undefined) }) });
  } catch { throw new ApiError(NETWORK_MESSAGE); }
  if (!r.ok) throw await toError(r);
  return (await r.json()) as T;
}
const json = (method: string, body?: unknown): RequestInit => ({ method, body: body === undefined ? undefined : JSON.stringify(body) });

/** Incremental SSE parser: feed it text chunks, get whole events back (events may be split across chunks). */
export function createSseParser(onEvent: (e: StreamEvent) => void) {
  let buf = "";
  return (chunk: string) => {
    buf += chunk;
    let i: number;
    while ((i = buf.indexOf("\n\n")) >= 0) {
      const raw = buf.slice(0, i); buf = buf.slice(i + 2);
      const data = raw.split("\n").filter((l) => l.startsWith("data:")).map((l) => l.slice(5).trimStart()).join("\n");
      if (data) { try { onEvent(JSON.parse(data) as StreamEvent); } catch { /* ignore malformed event */ } }
    }
  };
}

export const api = {
  authStatus: () => request<{ required: boolean }>("/api/auth/status"),
  login: (code: string) => request<{ ok: boolean }>("/api/auth/login", json("POST", { code })),
  stats: () => request<Stats>("/api/stats"),
  documents: () => request<Doc[]>("/api/documents"),
  deleteDocument: (id: string) => request<unknown>(`/api/documents/${id}`, json("DELETE")),
  deleteAllDocuments: () => request<{ deleted: number }>("/api/documents", json("DELETE")),
  conversations: () => request<ConversationSummary[]>("/api/conversations"),
  conversation: (id: string) => request<Conversation>(`/api/conversations/${id}`),
  deleteConversation: (id: string) => request<unknown>(`/api/conversations/${id}`, json("DELETE")),
  deleteAllConversations: () => request<{ deleted: number }>("/api/conversations", json("DELETE")),
  activity: (limit = 30, type?: string) => request<ActivityEvent[]>(`/api/activity?limit=${limit}${type ? `&type=${type}` : ""}`),
  settings: () => request<AppSettings>("/api/settings"),
  saveSettings: (s: Partial<Pick<AppSettings, "answer_language" | "detail" | "max_sources">>) => request<AppSettings>("/api/settings", json("PUT", s)),

  /** Upload with real progress (fetch cannot report upload progress). */
  uploadFile(file: File, onProgress: (pct: number) => void): Promise<UploadResult> {
    return new Promise((resolve, reject) => {
      const xhr = new XMLHttpRequest();
      xhr.open("POST", BASE + "/api/documents");
      if (getAccessCode()) xhr.setRequestHeader("X-Access-Code", getAccessCode());
      xhr.upload.onprogress = (e) => e.lengthComputable && onProgress(Math.round((e.loaded / e.total) * 100));
      xhr.onerror = () => reject(new ApiError(NETWORK_MESSAGE));
      xhr.onload = () => {
        if (xhr.status === 401) window.dispatchEvent(new Event("rm:auth-required"));
        try {
          const body = JSON.parse(xhr.responseText);
          if (xhr.status >= 400) return reject(new ApiError(typeof body.detail === "string" ? body.detail : "Upload failed. Please try again.", xhr.status));
          resolve((body as UploadResult[])[0]);
        } catch { reject(new ApiError("Upload failed. Please try again.", xhr.status)); }
      };
      const fd = new FormData(); fd.append("files", file, file.name);
      xhr.send(fd);
    });
  },

  /** Fetches the original file (auth header can't be sent by a plain link) and opens it, at the cited page for PDFs. */
  async openDocument(id: string, page?: number | null) {
    let r: Response;
    try { r = await fetch(`${BASE}/api/documents/${id}/file`, { headers: headers() }); } catch { throw new ApiError(NETWORK_MESSAGE); }
    if (!r.ok) throw await toError(r);
    const blob = await r.blob();
    const url = URL.createObjectURL(blob) + (page && blob.type === "application/pdf" ? `#page=${page}` : "");
    window.open(url, "_blank", "noopener");
    setTimeout(() => URL.revokeObjectURL(url.split("#")[0]), 60_000);
  },

  async streamChat(body: { question: string; conversation_id?: string | null; doc_ids?: string[] }, onEvent: (e: StreamEvent) => void, signal: AbortSignal) {
    let r: Response;
    try { r = await fetch(BASE + "/api/chat/stream", { method: "POST", signal, headers: headers({ "Content-Type": "application/json" }), body: JSON.stringify(body) }); }
    catch (e) { if ((e as Error).name === "AbortError") throw e; throw new ApiError(NETWORK_MESSAGE); }
    if (!r.ok || !r.body) throw await toError(r);
    const parse = createSseParser(onEvent);
    const reader = r.body.getReader(); const dec = new TextDecoder();
    for (;;) {
      const { done, value } = await reader.read();
      if (done) break;
      parse(dec.decode(value, { stream: true }));
    }
  },
};
