export type DocStatus = "processing" | "ready" | "failed";
export interface Doc { id: string; name: string; ext: string; size_kb: number; status: DocStatus; error: string | null; uploaded_at: string; pages: number; chunks: number }
export interface UploadResult { filename: string; accepted: boolean; document?: Doc; error?: string }
export interface Stats { documents: { ready: number; processing: number; failed: number }; library_kb: number; questions: number; conversations: number; ai_connected: boolean }
export type StepKey = "understand" | "search" | "analyze" | "write" | "verify" | "not_found" | "reply";
export interface Step { key: StepKey; ms: number; passages?: number; documents?: number; found?: boolean; revised?: boolean; checked?: number; confirmed?: number }
export type Match = "strong" | "good" | "weak";
export interface Source { number: number; doc_id: string; doc_name: string; page: number | null; section: string; text: string; cited: boolean; match: Match }
export type Confidence = "high" | "medium" | "low" | "insufficient" | "n/a";
export interface AnswerMeta { conversation_id: string; confidence: number; confidence_label: Confidence; language: "en" | "fr"; intent: string; generation_mode: string; sources: Source[]; steps: Step[]; latency_ms: number; unverified: number }
export interface Message { id: string; role: "user" | "assistant"; content: string; meta?: AnswerMeta; error?: string }
export interface ConversationSummary { id: string; title: string; collection: string; updated: string; messages: number }
export interface Conversation { id: string; title: string; messages: { role: "user" | "assistant"; content: string; ts: string; meta?: AnswerMeta }[] }
export interface ActivityEvent { id: string; ts: string; type: "document_added" | "document_failed" | "document_removed" | "question"; title: string; conversation_id?: string; steps?: Step[]; confidence_label?: Confidence; latency_ms?: number; documents?: string[]; error?: string }
export interface AppSettings { answer_language: "auto" | "en" | "fr"; detail: "concise" | "balanced" | "detailed"; max_sources: 3 | 5 | 8; ai_connected: boolean; version: string }
export type StreamEvent =
  | { type: "start"; conversation_id: string }
  | { type: "step"; name: string; state: "start" | "done" }
  | { type: "token"; text: string }
  | { type: "reset" }
  | { type: "final"; result: AnswerMeta & { answer: string } }
  | { type: "error"; message: string };
