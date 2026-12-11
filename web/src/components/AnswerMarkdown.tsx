import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { linkifyCitations } from "@/lib/utils";
import type { Source } from "@/lib/types";

export function AnswerMarkdown({ text, sources, onCite }: { text: string; sources: Source[]; onCite: (n: number) => void }) {
  return (
    <div className="md-body">
      <ReactMarkdown remarkPlugins={[remarkGfm]} components={{
        a: ({ href, children }) => {
          const m = /^#cite-(\d+)$/.exec(href ?? "");
          if (!m) return <span>{children}</span>; // no external links from model output
          const n = +m[1];
          return (
            <button type="button" onClick={() => onCite(n)} title={sources[n - 1]?.doc_name}
              className="mx-0.5 inline-grid h-[1.35rem] min-w-[1.35rem] -translate-y-px place-items-center rounded-md bg-accent px-1 align-middle text-[11px] font-semibold text-[#14202e] transition hover:scale-110">
              {n}
            </button>
          );
        },
      }}>
        {linkifyCitations(text, sources.length)}
      </ReactMarkdown>
    </div>
  );
}
