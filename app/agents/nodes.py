"""The five agents (+ two terminal responders). Each agent is a small, independently testable method.
Every agent has an LLM path and a deterministic fallback so the workflow still works offline."""
import logging
import re
import time

from ..config import Settings
from ..llm import LLM, LLMError
from ..rag.retriever import Retriever
from ..text_utils import concept_hit, concepts, detect_language, identifiers, normalize, numbers, sentences, tokenize
from .state import AgentState

log = logging.getLogger(__name__)
LANG = {"en": "English", "fr": "French"}
ANALYTICAL = re.compile(
    r"\b(why|cause|causes|fix|troubleshoot\w*|diagnos\w*|fail\w*|fault|error|issue|problem|solve|compare|difference|"
    r"not working|how (do|can|should) (i|we)|pourquoi|panne|erreur|probl[eè]me|r[eé]soudre|d[eé]pann\w*|diagnost\w*|"
    r"d[eé]faut|comparer|diff[eé]rence|comment (puis|r[eé]gler|corriger))\b", re.I)
SMALLTALK = re.compile(r"^\s*(hi|hello|hey|thanks|thank you|good (morning|evening)|bonjour|salut|bonsoir|merci)\b[\s!.,?]*$", re.I)
FOLLOWUP = re.compile(r"^\s*(and|what about|how about|et|et pour|alors|qu'en est-il)\b|\b(it|this|that|they|those|them|ce|cela|il|elle|ils|ça)\b", re.I)

OVERVIEW = re.compile(
    r"\b(nom|name|called|mod[eè]le|model|r[eé]f[eé]rence|fabricant|manufacturer|r[eé]sum\w*|summar\w*|pr[eé]sent\w*|overview|"
    r"de quoi (parle|traite)|what is (this|the document)|about (this|the) (document|file)|[aà] propos|d[eé]cri\w*|describe|"
    r"fonctionnalit\w*|features?|capabilit\w*|caract[eé]ristiques?|sp[eé]cifications?|specs?|qu'est[- ]ce que|c'est quoi|"
    r"explique\w* (le |ce )?(document|fichier|pdf)|le document|ce document|the document|this document)\b", re.I)
SUMMARY = re.compile(r"\b(r[eé]sum\w*|summar\w*|overview|de quoi (parle|traite)|about (this|the) (document|file)|[aà] propos|"
                     r"explique\w* (le |ce )?(document|fichier|pdf)|le document|ce document|the document|this document)\b", re.I)
# query expansion (FR/EN): vocabulary documents typically use for the same ideas
EXPAND = [
    (re.compile(r"\b(nom|name|called|mod[eè]le|model|fabricant|manufacturer|r[eé]f[eé]rence)\b", re.I),
     "nom du robot modèle fabricant fiche d'identité présentation robot name model manufacturer identity"),
    (re.compile(r"\b(fonctionnalit\w*|features?|capabilit\w*|fonctions?|fait|peut|possibilit\w*)\b", re.I),
     "fonctionnalités principales fonctions capacités features capabilities"),
    (re.compile(r"\b(caract[eé]ristiques?|sp[eé]cifications?|specs?|param[eè]tres?|technique)\b", re.I),
     "caractéristiques techniques paramètre valeur specifications"),
    (re.compile(r"\b(r[eé]sum\w*|summar\w*|overview|de quoi|[aà] propos|document|fichier)\b", re.I),
     "présentation générale introduction conclusion résumé overview"),
]


def expand_query(q: str) -> str:
    extra = " ".join(dict.fromkeys(t for rx, t in EXPAND if rx.search(q)))
    return f"{q} {extra}".strip() if extra else q


T = {
    "hello": {"en": "Hello! Ask me anything about your documents — I'll answer from them and show where each answer comes from.",
              "fr": "Bonjour ! Posez-moi vos questions sur vos documents — je réponds à partir d'eux et j'indique d'où vient chaque réponse."},
    "nodocs_nollm": {"en": "You haven't added any documents yet, and the AI writing service isn't connected, so I can't answer general questions right now. Add a document in **My Documents** and I'll answer from it.",
                     "fr": "Vous n'avez pas encore ajouté de document et le service de rédaction IA n'est pas connecté : je ne peux pas répondre aux questions générales pour le moment. Ajoutez un document dans **Mes documents** et je répondrai à partir de celui-ci."},
    "insufficient": {"en": "I couldn't find enough supporting information in the selected documents to answer this reliably.",
                     "fr": "Je n'ai pas trouvé assez d'informations dans les documents sélectionnés pour répondre de façon fiable."},
    "closest": {"en": "Closest passages found: ", "fr": "Passages les plus proches : "},
    "try": {"en": "Try rephrasing with terms used in the documents (model names, error codes, part numbers), or upload the relevant document.",
            "fr": "Reformulez avec les termes des documents (modèles, codes de défaut, références) ou importez le document concerné."},
    "intro": {"en": "Based on the documents:", "fr": "D'après les documents :"},
    "missing": {"en": "ℹ The documents do not mention {ids}; the passages above may concern a different part or model.",
                "fr": "ℹ Les documents ne mentionnent pas {ids} ; les passages ci-dessus concernent peut-être une autre référence."},
    "partial": {"en": "ℹ Only partially covered: no retrieved passage mentions {terms}. The passages above may not answer your question.",
                "fr": "ℹ Réponse partielle : aucun passage retrouvé ne mentionne {terms}. Les passages ci-dessus ne répondent peut-être pas à la question."},
    "unverified": {"en": "⚠ {n} statement(s) could not be verified against the sources — check them before relying on them.",
                   "fr": "⚠ {n} affirmation(s) non vérifiée(s) par les sources — à contrôler avant utilisation."},
}


def _cites(text: str) -> list[int]:
    return sorted({int(n) for g in re.findall(r"\[(\d+(?:\s*,\s*\d+)*)\]", text) for n in re.split(r"\s*,\s*", g)})


DETAIL_HINT = {"concise": "Be very concise: at most 3 sentences or 5 short steps.",
               "balanced": "Be concise.",
               "detailed": "Give a thorough, well-structured answer with the relevant context and caveats from the sources."}


class Agents:
    def __init__(self, s: Settings, llm: LLM, retriever: Retriever):
        self.s, self.llm, self.retriever = s, llm, retriever

    # ------------------------------------------------------------------------------------------ helpers
    def _try_llm(self, fn, *a, **kw):
        if not self.llm.available:
            return None
        try:
            return fn(*a, **kw)
        except LLMError as e:
            log.warning("LLM call failed, using fallback: %s", e)
            return None

    @staticmethod
    def _fmt_sources(sources: list[dict], limit: int = 1400) -> str:
        return "\n\n".join(
            f"[{i}] ({s['doc_name']}{', p.' + str(s['page']) if s['page'] else ''})\n{s['text'][:limit]}" for i, s in enumerate(sources, 1))

    def _best_sentences(self, col: str, question: str, sources: list[dict], n: int = 4, core: str | None = None):
        """Greedy concept-coverage selection of source sentences (extractive fallback).
        Each pick must add NEW question concepts, so multi-part questions get one sentence per part.
        Sentences inherit their section heading's terms; short lead-ins are joined with the next sentence.
        Returns [(score, source_no, sentence)] in reading order."""
        idx = self.retriever.index(col)
        cs = concepts(question)
        core_cs = concepts(core or question)
        total = sum(idx.cw(c) for c in cs) or 1.0
        cands = []  # (source_no, pos, text, matched concept set)
        keyed_rows: set[str] = set()
        scope = idx.scope_concepts(question)
        for no, src in enumerate(sources, 1):
            if scope and not any(idx.doc_has(src["doc_id"], c) for c in scope):
                continue  # question names a specific product/code; ignore other documents
            sec = set(tokenize(src.get("section", "")))
            sents = sentences(src["text"])
            for pos, sent in enumerate(sents):
                stoks = set(tokenize(sent))
                direct = {c for c in core_cs if concept_hit(c, stoks)}
                # key/value table row such as "Nom du robot Hiwonder JetArm": matches the question AND carries a value
                lead = set(tokenize(sent)[:2])  # "Modèle JetArm (kit complet…)": the label opens the row
                keyed = bool(direct) and any(concept_hit(c, lead) for c in direct) and len(sent) <= 90 and not re.search(r"[.!?]$", sent)
                row = (len(direct) >= 2 or keyed) and 12 <= len(sent) <= 120 and len(tokenize(sent)) > len(direct) and sent != src.get("section")
                if not row:
                    if len(sent) < 40 and not (pos + 1 < len(sents) and sent[-1:] in ".:"):
                        continue
                    if not re.search(r"[.!?:]$|\|", sent) and len(sent) < 80:
                        continue  # heading / title fragment
                if row and keyed:
                    keyed_rows.add(sent)
                text = sent if row or len(sent) >= 45 or pos + 1 >= len(sents) else f"{sent} {sents[pos + 1]}"
                toks = set(tokenize(text))
                m = {c for c in cs if concept_hit(c, toks)}
                if m:  # section-heading terms only add credit to sentences that already match directly
                    m |= {c for c in cs if concept_hit(c, toks | sec)}
                    cands.append((no, pos, text, m))
        chosen, covered = [], set()
        while len(chosen) < n and cands:
            gain = lambda c: sum(idx.cw(k) for k in c[3] - covered) / total - 0.01 * c[0] + (0.3 if c[2] in keyed_rows else 0)
            best = max(cands, key=gain)
            if gain(best) < 0.08:
                break
            chosen.append(best)
            covered |= best[3]
            cands.remove(best)
        picks = [(sum(idx.cw(k) for k in c[3]) / total, c[0], c[2]) for c in sorted(chosen, key=lambda c: (c[0], c[1]))]
        uncovered = [c for c in cs if c not in covered]
        return picks, [c[0] for c in uncovered], 1 - sum(idx.cw(c) for c in uncovered) / total

    # ------------------------------------------------------------------------------------- supervisor
    def supervisor(self, st: AgentState):
        q = st["question"].strip()
        pref = st.get("language_pref", "auto")
        lang = pref if pref in LANG else detect_language(q)
        hist = st.get("history") or []
        if SMALLTALK.match(q):
            return {"language": lang, "intent": "smalltalk"}, f"Small talk detected ({lang}); no retrieval needed."
        if st.get("no_documents"):
            return {"language": lang, "intent": "general", "standalone_question": q}, "No documents available; answering from general knowledge."
        standalone, queries = q, [q]
        overview = bool(OVERVIEW.search(q)) and len(q.split()) <= 14
        needs = bool(ANALYTICAL.search(q)) or len(q.split()) > 18
        plan = self._try_llm(self.llm.complete_json,
            "You are the supervisor of a technical RAG assistant. Analyse the user's last question given the chat history. "
            'Return JSON: {"standalone_question": str (rewrite so it is understandable without history, same language), '
            '"needs_analysis": bool (true only for troubleshooting, diagnosis, comparison or multi-step reasoning), '
            '"is_overview": bool (true for broad questions: what the document/product is, its name or model, a summary, its features), '
            '"search_queries": [up to 3 short retrieval queries: the question, a version with the vocabulary technical documents would use '
            '(e.g. "name of the robot" -> "model, manufacturer, identity, presentation"), and a translation into the OTHER of English/French]}.',
            "History:\n" + "\n".join(f"{m['role']}: {m['content'][:300]}" for m in hist[-4:]) + f"\n\nQuestion: {q}")
        if plan:
            standalone = plan.get("standalone_question") or q
            queries = [x for x in (plan.get("search_queries") or []) if isinstance(x, str)][:3] or [standalone]
            needs = bool(plan.get("needs_analysis", needs))
            overview = overview or bool(plan.get("is_overview"))
            mode = "LLM planning"
        else:
            prev = next((m["content"] for m in reversed(hist) if m["role"] == "user" and m.get("ok", True)), "")
            if prev and (len(q.split()) <= 3 or FOLLOWUP.search(q)):  # only genuine follow-ups inherit context
                standalone = f"{prev} {q}"
                queries = [standalone]
            mode = "heuristic planning"
        queries = list(dict.fromkeys([*queries, expand_query(standalone)]))[:4]
        needs = needs and not overview
        route = "RAG → Analysis → Technical → Verification" if needs else "RAG → Technical → Verification"
        return ({"language": lang, "intent": "analytical" if needs else "lookup", "standalone_question": standalone,
                 "search_queries": queries, "needs_analysis": needs, "revisions": 0, "missing_ids": [], "overview": overview,
                 "summary": bool(SUMMARY.search(q))},
                f"{mode}: lang={lang}, route={route}; queries={queries}")

    def general(self, st: AgentState):
        """No documents yet: still useful. Answers from general knowledge and says so (never claims document support)."""
        lang = st["language"]
        hist = "\n".join(f"{m['role']}: {m['content'][:400]}" for m in (st.get("history") or [])[-6:])
        system = ("You are RoboMind, a helpful assistant for robotics and technical documentation. The user has not uploaded any "
                  "documents yet, so answer from general knowledge. Be accurate and concise; if unsure or if the answer depends on a specific "
                  "product's documentation, say so instead of guessing exact values. Do not claim to have read any document. "
                  f"{DETAIL_HINT.get(st.get('detail'), DETAIL_HINT['balanced'])} Respond in {LANG[lang]}.")
        text = self._generate(system, (f"Conversation so far:\n{hist}\n\n" if hist else "") + f"Question: {st['standalone_question']}", bool(st.get("stream")), False) \
            if self.llm.available else None
        if text is None:
            return ({"answer": T["nodocs_nollm"][lang], "generation_mode": "none", "sources": [], "confidence": 0.0, "confidence_label": "n/a"},
                    "No documents and no AI service: explained how to proceed.")
        return ({"answer": text, "generation_mode": "general", "sources": [], "confidence": 0.0, "confidence_label": "n/a", "claims": []},
                "Answered from general knowledge (no documents).")

    def smalltalk(self, st: AgentState):
        return {"answer": T["hello"][st["language"]], "generation_mode": "none", "sources": [], "confidence": 1.0,
                "confidence_label": "n/a"}, "Greeting answered directly."

    # ------------------------------------------------------------------------------------------- rag
    def rag(self, st: AgentState):
        doc_ids = st.get("doc_ids") or None
        res = self.retriever.search(st["search_queries"], st["collection"], st.get("top_k"), doc_ids=doc_ids)
        sources = [r.to_dict() for r in res]
        if st.get("overview"):  # broad question: add representative passages (title / identity table / spread through the doc)
            n_docs = len({c.doc_id for c in self.retriever.overview(st["collection"], doc_ids, per_doc=1, max_docs=50)})
            per_doc = (4 if n_docs <= 1 else 3) if st.get("summary") else 2
            anchors = [c.to_dict() for c in self.retriever.overview(st["collection"], doc_ids, per_doc=per_doc)]
            lead = anchors if st.get("summary") else sources          # summaries: representative passages first
            tail = sources if st.get("summary") else anchors
            merged = lead + [x for x in tail if x["id"] not in {y["id"] for y in lead}]
            sources = merged[: (12 if st.get("summary") else max(st.get("top_k") or 5, 8))]
        best = max((x["relevance"] for x in sources), default=0.0)
        best_sem = max((x.get("semantic", 0.0) for x in sources), default=0.0)
        # Abstain only when evidence is genuinely absent. Broad questions are answerable from the document itself, and when an
        # LLM is available a modest signal is enough: it is instructed to say what the passages do not cover.
        floor = 0.12 if self.llm.available else self.s.min_relevance
        ok = bool(sources) and (best >= floor or best_sem >= 0.45 or bool(st.get("overview")))
        have = set(tokenize(" ".join(x["text"] for x in sources)))
        have |= {p for x in have for p in x.split("-")}
        missing = [i.upper() for i in identifiers(st["standalone_question"]) if i not in have]
        return ({"sources": sources, "best_relevance": best, "sufficient": ok, "missing_ids": missing},
                f"{len(sources)} passages (hybrid + rerank); best relevance {best:.2f} "
                f"{'≥' if ok else '<'} threshold {floor}" + ("; broad question" if st.get("overview") else "")
                + (f"; identifiers not found in any passage: {missing}" if missing else ""))

    def insufficient(self, st: AgentState):
        lang, src = st["language"], st.get("sources") or []
        txt = T["insufficient"][lang]
        if src:
            names = "; ".join(dict.fromkeys(f"{s['doc_name']}" + (f" p.{s['page']}" if s["page"] else "") for s in src[:2]))
            txt += f"\n\n{T['closest'][lang]}{names}."
        txt += f"\n\n{T['try'][lang]}"
        return {"answer": txt, "generation_mode": "none", "confidence": 0.0, "confidence_label": "insufficient",
                "claims": [], "unsupported": [], "support_ratio": 0.0}, "Abstained: retrieved evidence below relevance threshold."

    # ---------------------------------------------------------------------------------------- analysis
    def analysis(self, st: AgentState):
        q, sources = st["standalone_question"], st["sources"]
        text = self._try_llm(self.llm.complete,
            "You are a technical analyst. From the numbered sources only, write brief notes: (1) the technical problem or "
            "information need, (2) the key facts with their [n] source numbers, (3) anything the sources do NOT cover. "
            "Do not invent anything.", f"Question: {q}\n\nSources:\n{self._fmt_sources(sources)}", 600)
        mode = "LLM"
        if text is None:
            facts, _, _ = self._best_sentences(st["collection"], q, sources, 5)
            text = "Key facts:\n" + "\n".join(f"- {s} [{no}]" for _, no, s in facts)
            mode = "extractive"
        return {"analysis": text}, f"Analysis ({mode}) over {len(sources)} passages."

    # ------------------------------------------------------------------------------------- technical
    def technical(self, st: AgentState):
        q, lang, sources = st["standalone_question"], st["language"], st["sources"]
        rev = st.get("revisions", 0)
        hist = "\n".join(f"{m['role']}: {m['content'][:300]}" for m in (st.get("history") or [])[-4:])
        user = (f"Sources:\n{self._fmt_sources(sources)}\n\n"
                + (f"Analyst notes:\n{st['analysis']}\n\n" if st.get("analysis") else "")
                + (f"Chat history:\n{hist}\n\n" if hist else "")
                + (f"REVISION REQUIRED. A verifier found unsupported statements; remove or correct them:\n{st['feedback']}\n\n" if st.get("feedback") else "")
                + f"Question: {q}")
        partial = False
        system = ("You are RoboMind, a precise technical assistant for robotics engineers. Answer ONLY from the numbered sources. "
                  "Cite every factual statement with its source number like [1] or [1][2]. Never invent values (torques, voltages, "
                  "codes, part numbers). If the sources only partly answer, say exactly what is missing. Use numbered steps for "
                  f"procedures. {DETAIL_HINT.get(st.get('detail'), DETAIL_HINT['balanced'])} Respond in {LANG[lang]}.")
        text = self._generate(system, user, bool(st.get("stream")), rev > 0 or bool(st.get("feedback")))
        mode = "llm"
        if text is None:
            mode = "extractive"
            q_ext = " ".join(st.get("search_queries") or [q])
            n_pick = 7 if st.get("summary") else 6 if st.get("overview") else {"concise": 2, "detailed": 6}.get(st.get("detail"), 4)
            picks, uncovered, coverage = self._best_sentences(st["collection"], q_ext, sources, n_pick, core=q)
            if st.get("summary"):
                text = T["intro"][lang] + "\n" + "\n".join(self._outline(sources))
                uncovered = []
            else:
                text = T["intro"][lang] + "\n" + "\n".join(f"- {s.rstrip('.')} [{no}]." for _, no, s in picks)
            core_miss = [c for c in uncovered if c in {k[0] for k in concepts(q)}]
            if core_miss and coverage < 0.5 and not st.get("overview"):  # passages match the entity but not what was asked about
                partial = True
                text += "\n\n" + T["partial"][lang].format(terms=", ".join(core_miss[:5]))
        return ({"answer": text, "generation_mode": mode, "partial": partial, "revisions": rev + (1 if st.get("feedback") else 0)},
                f"Draft answer generated ({mode}{', revision ' + str(rev + 1) if st.get('feedback') else ''}); cites {_cites(text) or 'none'}.")

    @staticmethod
    def _outline(sources: list[dict]) -> list[str]:
        """Offline summary: one bullet per document section = heading + its first full sentence, in reading order."""
        rows, seen = [], set()
        for no, src in sorted(enumerate(sources, 1), key=lambda x: (x[1]["doc_name"], x[1]["page"] or 0, x[1].get("id", ""))):
            sent = next((x for x in sentences(src["text"]) if len(x) > 45 and re.search(r"[.!?]$", x)), "")
            sent = re.sub(r"\s+\d+\.\s+[A-ZÀ-Ý][^.]{0,40}$", "", sent).rstrip(".")
            sec = re.sub(r"^\d+[.)]?\s*", "", src.get("section", "")).strip()
            key = sent[:60]
            if sent and key not in seen:
                seen.add(key)
                rows.append(f"- **{sec}** — {sent} [{no}]." if sec and sec not in sent else f"- {sent} [{no}].")
        return rows[:8] or [f"- {src['text'][:160]} [{i}]" for i, src in list(enumerate(sources, 1))[:3]]

    def _generate(self, system: str, user: str, stream: bool, restarted: bool):
        """LLM generation. When streaming, token deltas are pushed to the client through LangGraph's custom stream."""
        if not self.llm.available:
            return None
        write = None
        if stream:
            try:
                from langgraph.config import get_stream_writer
                write = get_stream_writer()
            except Exception:  # not running inside a streaming graph
                write = None
        if write is None:
            return self._try_llm(self.llm.complete, system, user, 1000)
        if restarted:
            write({"type": "reset"})
        buf: list[str] = []
        try:
            for d in self.llm.stream(system, user, 1000):
                buf.append(d)
                write({"type": "token", "text": d})
            return "".join(buf).strip() or None
        except LLMError as e:
            log.warning("LLM stream failed, retrying without streaming: %s", e)
            if buf:
                write({"type": "reset"})
            return self._try_llm(self.llm.complete, system, user, 1000)

    # -------------------------------------------------------------------------------- verification
    def _support(self, col: str, claim: str, sources: list[dict], cited: list[int], scope=()) -> tuple[float, str]:
        """IDF-weighted share of the claim's concepts found in one 1-2 sentence window of a cited source; every number must match."""
        idx = self.retriever.index(col)
        body = re.sub(r"\[\d+\]", " ", claim)
        cs = concepts(body)
        if not cs:
            return 1.0, ""
        pool = [sources[i - 1] for i in cited if 0 < i <= len(sources)] or sources
        total = sum(idx.cw(c) for c in cs)
        best = 0.0
        for src in pool:
            sents = sentences(src["text"])
            for w in range(len(sents)):
                win = set(tokenize(" ".join(sents[w:w + 2])))
                best = max(best, sum(idx.cw(c) for c in cs if concept_hit(c, win)) / total)
        note = ""
        if scope and not any(idx.doc_has(src["doc_id"], c) for src in pool for c in scope):
            best *= 0.3
            names = ", ".join(c[0] for c in scope)
            note = f"cited passage ({', '.join(dict.fromkeys(x['doc_name'] for x in pool))}) never mentions {names}"
        pool_text = normalize(" ".join(s["text"] for s in pool)).replace(",", ".")
        missing = [n for n in numbers(claim) if not re.search(rf"(?<![\d.]){re.escape(n)}(?![\d])", pool_text)]
        if missing:
            best *= 0.4
            note = (note + "; " if note else "") + f"value(s) {missing} not found in cited sources"
        return best, note

    def verification(self, st: AgentState):
        ans, sources, lang = st["answer"], st["sources"], st["language"]
        claims = []
        scope = self.retriever.index(st["collection"]).scope_concepts(st["standalone_question"])
        for line in re.split(r"\n+", ans):
            for sent in sentences(line.lstrip("-•* ")):
                body = re.sub(r"\[\d+\]", "", sent).strip()
                if len(body) < 12 or body.rstrip(":").lower() in {T["intro"]["en"].lower().rstrip(":"), T["intro"]["fr"].lower().rstrip(":")} \
                        or sent.startswith(("⚠", "ℹ")):
                    continue
                score, note = self._support(st["collection"], sent, sources, _cites(sent), scope)
                claims.append({"claim": sent, "support": round(score, 2), "supported": score >= self.s.support_threshold, "note": note})
        # Optional second opinion from the LLM judge (can only ADD unsupported claims, never remove them)
        judge = self._try_llm(self.llm.complete_json,
            'You verify answers against sources. Return JSON {"unsupported": [exact statements from the ANSWER not '
            'supported by the SOURCES, including any numbers/values that do not appear in them]}.',
            f"SOURCES:\n{self._fmt_sources(sources)}\n\nANSWER:\n{ans}", 500)
        if judge:
            for u in judge.get("unsupported", []):
                for c in claims:
                    if isinstance(u, str) and u[:40] and u[:40] in c["claim"] and c["supported"]:
                        c.update(supported=False, note="flagged by LLM judge")
        unsupported = [c["claim"] for c in claims if not c["supported"]]
        ratio = (sum(c["supported"] for c in claims) / len(claims)) if claims else 0.0
        # Evidence strength = best relevance among the passages the answer cites (extra weak passages must not drag a
        # well-cited answer down); falls back to the best retrieved passage when nothing is cited.
        cited_rel = [sources[i - 1]["relevance"] for i in _cites(ans) if 0 < i <= len(sources)]
        evidence = max(cited_rel) if cited_rel else max((s["relevance"] for s in sources), default=0.0)
        conf = round(0.4 * evidence + 0.6 * ratio, 3)
        missing = st.get("missing_ids") or []
        if missing or st.get("partial"):
            conf = round(conf * 0.6, 3)
        label = "high" if conf >= 0.7 else "medium" if conf >= 0.45 else "low"
        out = {"claims": claims, "unsupported": unsupported, "support_ratio": round(ratio, 3), "confidence": conf,
               "confidence_label": label}
        can_revise = judge is not None or self.llm.available
        if unsupported and ratio < 0.6 and st.get("revisions", 0) < 1 and st.get("generation_mode") == "llm" and can_revise:
            out["feedback"] = "\n".join(f"- {u}" for u in unsupported)
        else:
            out["feedback"] = ""
            if unsupported:
                out["answer"] = ans + "\n\n" + T["unverified"][lang].format(n=len(unsupported))
        if missing:
            out["answer"] = out.get("answer", ans) + "\n\n" + T["missing"][lang].format(ids=", ".join(missing))
        return out, (f"{len(claims)} claims checked, {len(unsupported)} unsupported; support {ratio:.0%}; "
                     f"confidence {conf:.2f} ({label})" + ("; requesting revision" if out["feedback"] else ""))

    # --------------------------------------------------------------------------------------- routing
    @staticmethod
    def route_supervisor(st): return {"smalltalk": "smalltalk", "general": "general"}.get(st["intent"], "rag")

    @staticmethod
    def route_rag(st):
        return "insufficient" if not st["sufficient"] else ("analysis" if st["needs_analysis"] else "technical")

    @staticmethod
    def route_verification(st): return "technical" if st.get("feedback") else "end"
