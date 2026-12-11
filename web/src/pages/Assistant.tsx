import { useQueryClient } from "@tanstack/react-query";
import { ArrowUp, Check, ChevronDown, Copy, FileSearch, Info, PanelLeft, Plus, RefreshCw, Square, X } from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { AnswerMarkdown } from "@/components/AnswerMarkdown";
import { ConfidenceBadge } from "@/components/ConfidenceBadge";
import { ConversationList } from "@/components/ConversationList";
import { LogoMark } from "@/components/Logo";
import { SourceChip, SourceDrawer } from "@/components/SourceViews";
import { fromSteps, NODE_TO_KEY, StepTimeline, type Item } from "@/components/StepTimeline";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { ConfirmDialog, Dialog } from "@/components/ui/Dialog";
import { api, ApiError } from "@/lib/api";
import { useI18n } from "@/lib/i18n";
import { useDocuments, useStats } from "@/lib/queries";
import { useToast } from "@/lib/toast";
import type { AnswerMeta, Message, Source } from "@/lib/types";
import { cn, uid } from "@/lib/utils";

const MAX_CHARS = 2000;

function AssistantMessage({ m, last, onRegenerate, onCite }: { m: Message; last: boolean; onRegenerate: () => void; onCite: (s: Source) => void }) {
  const { t } = useI18n();
  const [copied, setCopied] = useState(false);
  const [how, setHow] = useState(false);
  const meta = m.meta;
  const sources = meta?.sources ?? [];
  const copy = async () => { try { await navigator.clipboard.writeText(m.content); setCopied(true); setTimeout(() => setCopied(false), 1800); } catch { /* clipboard unavailable */ } };
  return (
    <div className="flex gap-3 animate-fade-up">
      <LogoMark className="mt-0.5 h-8 w-8 shrink-0" />
      <div className="min-w-0 flex-1">
        {m.error ? (
          <div role="alert" className="rounded-2xl border border-bad/30 bg-bad/5 px-4 py-3 text-sm">
            <p>{m.error}</p>
            {last && <Button variant="secondary" size="sm" className="mt-3" onClick={onRegenerate}><RefreshCw className="h-3.5 w-3.5" />{t("common.retry")}</Button>}
          </div>
        ) : (<>
          <AnswerMarkdown text={m.content} sources={sources} onCite={(n) => sources[n - 1] && onCite(sources[n - 1])} />
          {meta && (
            <div className="mt-3 space-y-3">
              <div className="flex flex-wrap items-center gap-2">
                {meta.generation_mode === "general" ? <Badge tone="neutral"><Info className="h-3.5 w-3.5" />{t("chat.general")}</Badge> : <ConfidenceBadge label={meta.confidence_label} />}
                {meta.generation_mode === "extractive" && <span className="text-xs text-muted">{t("chat.quoted")}</span>}
                {meta.unverified > 0 && <span className="text-xs text-warn">{t("chat.unverified", { count: meta.unverified })}</span>}
              </div>
              {sources.length > 0 && (
                <div>
                  <p className="mb-2 text-xs font-semibold uppercase tracking-wider text-muted">{t("chat.sources")}</p>
                  <div className="grid gap-2 sm:grid-cols-2">{sources.map((s) => <SourceChip key={s.number} source={s} onOpen={() => onCite(s)} />)}</div>
                </div>
              )}
              <div className="flex flex-wrap items-center gap-1 text-muted">
                <Button variant="ghost" size="sm" onClick={copy}>{copied ? <Check className="h-3.5 w-3.5" /> : <Copy className="h-3.5 w-3.5" />}{copied ? t("common.copied") : t("common.copy")}</Button>
                {last && <Button variant="ghost" size="sm" onClick={onRegenerate}><RefreshCw className="h-3.5 w-3.5" />{t("chat.regenerate")}</Button>}
                <Button variant="ghost" size="sm" aria-expanded={how} onClick={() => setHow(!how)}><ChevronDown className={cn("h-3.5 w-3.5 transition", how && "rotate-180")} />{how ? t("chat.hideHow") : t("chat.how")}</Button>
              </div>
              {how && <div className="rounded-xl border border-line bg-surface p-4"><StepTimeline items={fromSteps(meta.steps, t)} compact /></div>}
            </div>
          )}
        </>)}
      </div>
    </div>
  );
}

export default function Assistant() {
  const { t } = useI18n();
  const toast = useToast();
  const qc = useQueryClient();
  const [params, setParams] = useSearchParams();
  const docs = useDocuments();
  const stats = useStats();
  const [messages, setMessages] = useState<Message[]>([]);
  const [conversationId, setConversationId] = useState<string | null>(null);
  const [scope, setScope] = useState<string[]>([]);
  const [draftScope, setDraftScope] = useState<string[]>([]);
  const [scopeOpen, setScopeOpen] = useState(false);
  const [historyOpen, setHistoryOpen] = useState(false);
  const [live, setLive] = useState<{ items: Item[]; text: string } | null>(null);
  const [input, setInput] = useState("");
  const [source, setSource] = useState<Source | null>(null);
  const [toDelete, setToDelete] = useState<{ id: string; title: string } | null>(null);
  const [hideBanner, setHideBanner] = useState(false);
  const abort = useRef<AbortController | null>(null);
  const scroller = useRef<HTMLDivElement>(null);
  const area = useRef<HTMLTextAreaElement>(null);
  const stick = useRef(true);
  const lastQuestion = useRef("");

  const ready = docs.data?.filter((d) => d.status === "ready") ?? [];
  const processing = docs.data?.some((d) => d.status === "processing") ?? false;
  const streaming = live !== null;
  const cParam = params.get("c"), docParam = params.get("doc");

  // open a conversation from the URL (?c=)
  useEffect(() => {
    if (!cParam || cParam === conversationId) return;
    let dead = false;
    api.conversation(cParam).then((c) => {
      if (dead) return;
      setConversationId(c.id);
      setMessages(c.messages.map((m) => ({ id: uid(), role: m.role, content: m.content, meta: m.meta as AnswerMeta | undefined })));
      stick.current = true;
    }).catch((e: Error) => { toast("error", e.message); setParams({}, { replace: true }); });
    return () => { dead = true; };
  }, [cParam]); // eslint-disable-line react-hooks/exhaustive-deps

  // preselect a document (?doc=)
  useEffect(() => { if (docParam) { setScope([docParam]); setParams((p) => { p.delete("doc"); return p; }, { replace: true }); } }, [docParam]); // eslint-disable-line react-hooks/exhaustive-deps

  // drop scoped documents that no longer exist
  useEffect(() => { if (docs.data && scope.length) { const ids = new Set(ready.map((d) => d.id)); if (scope.some((i) => !ids.has(i))) setScope(scope.filter((i) => ids.has(i))); } }, [docs.data]); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => { if (stick.current) scroller.current?.scrollTo({ top: scroller.current.scrollHeight, behavior: "smooth" }); }, [messages, live]);
  useEffect(() => { const a = area.current; if (a) { a.style.height = "auto"; a.style.height = `${Math.min(a.scrollHeight, 180)}px`; } }, [input]);

  const newChat = useCallback(() => { abort.current?.abort(); setConversationId(null); setMessages([]); setLive(null); setParams({}, { replace: true }); setHistoryOpen(false); }, [setParams]);

  const send = useCallback(async (question: string) => {
    const q = question.trim();
    if (!q || abort.current) return;
    lastQuestion.current = q;
    stick.current = true;
    setMessages((m) => [...m.filter((x) => !x.error), { id: uid(), role: "user", content: q }]);
    setInput("");
    setLive({ items: [], text: "" });
    const ctrl = new AbortController();
    abort.current = ctrl;
    let items: Item[] = [], text = "", finished = false;
    const push = () => setLive({ items: [...items], text });
    try {
      await api.streamChat({ question: q, conversation_id: conversationId, doc_ids: scope.length ? scope : undefined }, (ev) => {
        if (ev.type === "start") { setConversationId(ev.conversation_id); }
        else if (ev.type === "step") {
          const key = NODE_TO_KEY[ev.name];
          if (!key) return;
          if (ev.state === "start") items = [...items, { key, state: "active" }];
          else items = items.map((i, idx) => (idx === items.map((x) => x.key).lastIndexOf(key) ? { ...i, state: "done" } : i));
          push();
        } else if (ev.type === "token") { text += ev.text; push(); }
        else if (ev.type === "reset") { text = ""; push(); }
        else if (ev.type === "final") {
          finished = true;
          const { answer, ...meta } = ev.result;
          setMessages((m) => [...m, { id: uid(), role: "assistant", content: answer, meta }]);
          setParams({ c: meta.conversation_id }, { replace: true });
          for (const k of ["conversations", "stats", "activity"]) qc.invalidateQueries({ queryKey: [k] });
        } else if (ev.type === "error") { finished = true; setMessages((m) => [...m, { id: uid(), role: "assistant", content: "", error: ev.message }]); }
      }, ctrl.signal);
      if (!finished) setMessages((m) => [...m, { id: uid(), role: "assistant", content: "", error: t("err.load") }]);
    } catch (e) {
      const stopped = (e as Error).name === "AbortError";
      setMessages((m) => [...m, { id: uid(), role: "assistant", content: "", error: stopped ? t("chat.stopped") : e instanceof ApiError ? e.message : t("err.load") }]);
    } finally { abort.current = null; setLive(null); }
  }, [conversationId, scope, qc, setParams, t]);

  const onKey = (e: React.KeyboardEvent) => { if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) { e.preventDefault(); void send(input); } };
  const lastIdx = messages.length - 1;
  const confirmDelete = async () => {
    if (!toDelete) return;
    try { await api.deleteConversation(toDelete.id); toast("success", t("chat.deleted")); if (toDelete.id === conversationId) newChat(); qc.invalidateQueries({ queryKey: ["conversations"] }); qc.invalidateQueries({ queryKey: ["stats"] }); }
    catch (e) { toast("error", (e as Error).message); }
    setToDelete(null);
  };
  const scopeLabel = scope.length === 0 ? t("chat.scope.all") : t("chat.scope.some", { count: scope.length });

  return (
    <div className="flex h-[calc(100dvh-7.5rem)] md:h-dvh">
      <aside className="hidden w-72 shrink-0 border-r border-line bg-surface lg:block">
        <ConversationList activeId={conversationId} onNew={newChat} onSelect={(id) => setParams({ c: id })} onDelete={(id, title) => setToDelete({ id, title })} />
      </aside>

      <section className="flex min-w-0 flex-1 flex-col">
        <div className="flex items-center gap-2 border-b border-line px-4 py-2.5 md:px-6">
          <Button variant="ghost" size="icon" className="lg:hidden" aria-label={t("chat.history")} onClick={() => setHistoryOpen(true)}><PanelLeft className="h-5 w-5" /></Button>
          <h1 className="hidden flex-1 truncate font-display text-lg font-semibold sm:block">{t("nav.assistant")}</h1><div className="flex-1 sm:hidden" />
          <Button variant="secondary" size="sm" onClick={() => { setDraftScope(scope); setScopeOpen(true); }} disabled={ready.length === 0}><FileSearch className="h-4 w-4" /><span className="hidden text-muted sm:inline">{t("chat.scope.label")}:</span><span className="max-w-[9rem] truncate">{scopeLabel}</span></Button>
          <Button variant="ghost" size="icon" className="lg:hidden" aria-label={t("chat.new")} title={t("chat.new")} onClick={newChat}><Plus className="h-5 w-5" /></Button>
        </div>

        <div ref={scroller} onScroll={(e) => { const el = e.currentTarget; stick.current = el.scrollHeight - el.scrollTop - el.clientHeight < 120; }} className="flex-1 overflow-y-auto">
          <div className="mx-auto w-full max-w-3xl space-y-7 px-4 py-6 md:px-6">
            {messages.length === 0 && !streaming && (
              <div className="flex flex-col items-center px-2 pt-8 text-center animate-fade-up">
                <LogoMark className="mb-5 h-14 w-14" />
                <h2 className="text-2xl font-semibold sm:text-3xl">{t("chat.empty.title")}</h2>
                <p className="mt-2 max-w-md text-[15px] text-muted">{t("chat.empty.desc")}</p>
                {docs.isSuccess && ready.length === 0 && (
                  <div className="mt-5 max-w-md rounded-xl bg-accent-soft px-4 py-3 text-sm">
                    <p>{processing ? t("chat.waiting") : t("chat.nodocs.banner")}</p>
                    {!processing && <Link to="/documents" className="mt-1 inline-block font-medium underline">{t("chat.nodocs.cta")} →</Link>}
                  </div>
                )}
                <ul className="mt-6 space-y-2 text-left text-sm text-muted">{(["chat.tip.1", "chat.tip.2", "chat.tip.3"] as const).map((k) => <li key={k} className="flex gap-2"><span className="mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full bg-accent" />{t(k)}</li>)}</ul>
              </div>
            )}
            {messages.map((m, i) => m.role === "user" ? (
              <div key={m.id} className="flex justify-end animate-fade-up"><p className="max-w-[85%] whitespace-pre-wrap rounded-2xl rounded-br-md bg-primary px-4 py-2.5 text-[15px] text-primary-fg">{m.content}</p></div>
            ) : <AssistantMessage key={m.id} m={m} last={i === lastIdx && !streaming} onRegenerate={() => void send(lastQuestion.current)} onCite={setSource} />)}

            {live && (
              <div className="flex gap-3 animate-fade-up" aria-live="polite" aria-busy>
                <LogoMark className="mt-0.5 h-8 w-8 shrink-0" />
                <div className="min-w-0 flex-1 space-y-4">
                  {live.items.length > 0 && !live.text && <div className="rounded-xl border border-line bg-surface p-4"><StepTimeline items={live.items} compact /></div>}
                  {live.text && <div className="md-body whitespace-pre-wrap">{live.text}<span className="ml-0.5 inline-block h-4 w-1.5 translate-y-0.5 animate-pulse-dot rounded-sm bg-accent" /></div>}
                  {live.items.length === 0 && !live.text && <div className="flex gap-1.5 pt-2">{[0, 1, 2].map((i) => <span key={i} className="h-2 w-2 animate-pulse-dot rounded-full bg-muted" style={{ animationDelay: `${i * 0.2}s` }} />)}</div>}
                </div>
              </div>
            )}
          </div>
        </div>

        {(
          <div className="border-t border-line bg-bg px-4 pb-3 pt-3 md:px-6">
            <div className="mx-auto max-w-3xl">
              {stats.data && !stats.data.ai_connected && !hideBanner && (
                <div className="mb-2 flex items-start gap-2 rounded-xl bg-accent-soft px-3 py-2 text-xs"><Info className="mt-0.5 h-3.5 w-3.5 shrink-0" /><p className="flex-1"><b>{t("banner.basic.title")}.</b> {t("banner.basic.body")}</p><button aria-label={t("common.close")} onClick={() => setHideBanner(true)}><X className="h-3.5 w-3.5" /></button></div>
              )}
              <div className="flex items-end gap-2 rounded-2xl border border-line bg-surface p-2 shadow-card focus-within:border-accent">
                <textarea ref={area} value={input} rows={1} maxLength={MAX_CHARS} onChange={(e) => setInput(e.target.value)} onKeyDown={onKey} placeholder={t("chat.placeholder")} aria-label={t("chat.placeholder")} className="max-h-44 min-h-[2.5rem] flex-1 resize-none bg-transparent px-3 py-2 text-[15px] placeholder:text-muted focus:outline-none focus-visible:ring-0 focus-visible:ring-offset-0" />
                {streaming
                  ? <Button size="icon" variant="secondary" aria-label={t("chat.stop")} title={t("chat.stop")} onClick={() => abort.current?.abort()}><Square className="h-4 w-4 fill-current" /></Button>
                  : <Button size="icon" aria-label={t("chat.send")} title={t("chat.send")} disabled={!input.trim()} onClick={() => void send(input)}><ArrowUp className="h-4 w-4" /></Button>}
              </div>
              {input.length > MAX_CHARS * 0.8 && <p className="mt-1 text-right text-xs text-muted">{t("chat.chars", { n: input.length, max: MAX_CHARS })}</p>}
            </div>
          </div>
        )}
      </section>

      <SourceDrawer source={source} onClose={() => setSource(null)} />

      <Dialog open={historyOpen} onOpenChange={setHistoryOpen} side="right" title={t("chat.conversations")} className="max-w-sm">
        <div className="-mx-5 -my-4 h-[calc(100dvh-5rem)]"><ConversationList activeId={conversationId} onNew={newChat} onSelect={(id) => { setParams({ c: id }); setHistoryOpen(false); }} onDelete={(id, title) => setToDelete({ id, title })} /></div>
      </Dialog>

      <Dialog open={scopeOpen} onOpenChange={setScopeOpen} title={t("chat.scope.title")} description={t("chat.scope.desc")}>
        <div className="space-y-2">
          <label className="flex cursor-pointer items-center gap-3 rounded-xl border border-line p-3 hover:bg-surface2/60"><input type="radio" name="scope" checked={draftScope.length === 0} onChange={() => setDraftScope([])} className="h-4 w-4 accent-[rgb(var(--accent))]" /><span className="text-sm font-medium">{t("chat.scope.everything")}</span></label>
          {ready.map((d) => (
            <label key={d.id} className="flex cursor-pointer items-center gap-3 rounded-xl border border-line p-3 hover:bg-surface2/60">
              <input type="checkbox" checked={draftScope.includes(d.id)} onChange={(e) => setDraftScope(e.target.checked ? [...draftScope, d.id] : draftScope.filter((i) => i !== d.id))} className="h-4 w-4 accent-[rgb(var(--accent))]" />
              <span className="min-w-0 truncate text-sm">{d.name}</span>
            </label>
          ))}
        </div>
        <Button className="mt-4 w-full" onClick={() => { setScope(draftScope); setScopeOpen(false); }}>{t("chat.scope.apply")}</Button>
      </Dialog>

      <ConfirmDialog open={!!toDelete} onOpenChange={(o) => !o && setToDelete(null)} title={t("chat.delete.title")} body={`${toDelete?.title ?? ""} — ${t("chat.delete.body")}`} confirmLabel={t("common.delete")} onConfirm={() => void confirmDelete()} />
    </div>
  );
}
