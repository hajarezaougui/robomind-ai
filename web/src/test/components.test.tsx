import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { AnswerMarkdown } from "@/components/AnswerMarkdown";
import { ConfidenceBadge } from "@/components/ConfidenceBadge";
import { fromSteps, StepTimeline } from "@/components/StepTimeline";
import { Segmented } from "@/components/ui/Segmented";
import { I18nProvider, translate } from "@/lib/i18n";
import type { Source, Step } from "@/lib/types";

const src = (n: number): Source => ({ number: n, doc_id: "d", doc_name: `doc${n}.pdf`, page: 2, section: "", text: "x", cited: true, match: "strong" });
const wrap = (ui: React.ReactNode) => render(<I18nProvider>{ui}</I18nProvider>);

describe("components", () => {
  it("renders citations as buttons that report their number; unknown numbers stay text; no external links", async () => {
    const onCite = vi.fn();
    wrap(<AnswerMarkdown text={"Value is 24 [1]. Also [7]. [evil](http://evil.example)"} sources={[src(1)]} onCite={onCite} />);
    await userEvent.click(screen.getByRole("button", { name: "1" }));
    expect(onCite).toHaveBeenCalledWith(1);
    expect(screen.getByText(/\[7\]/)).toBeInTheDocument();
    expect(document.querySelector("a")).toBeNull();
  });
  it("renders markdown safely (no raw HTML execution)", () => {
    wrap(<AnswerMarkdown text={"**bold** <img src=x onerror=alert(1)>"} sources={[]} onCite={() => {}} />);
    expect(screen.getByText("bold").tagName).toBe("STRONG");
    expect(document.querySelector("img")).toBeNull();
  });
  it("shows the agent workflow in plain language", () => {
    const steps: Step[] = [{ key: "understand", ms: 1 }, { key: "search", ms: 4, passages: 5, documents: 2, found: true }, { key: "write", ms: 2 }, { key: "verify", ms: 3, checked: 2, confirmed: 2 }];
    wrap(<StepTimeline items={fromSteps(steps, (k, p) => translate("en", k, p))} />);
    expect(screen.getByText("Searched your documents")).toBeInTheDocument();
    expect(screen.getByText("Found 5 relevant passages in 2 documents")).toBeInTheDocument();
    expect(screen.getByText("2 of 2 statements confirmed by your documents")).toBeInTheDocument();
    expect(document.body.textContent).not.toMatch(/supervisor|rag|technical|verification|embedding/i);
  });
  it("labels confidence in friendly words and hides n/a", () => {
    const { rerender } = wrap(<ConfidenceBadge label="high" />);
    expect(screen.getByText("Well supported")).toBeInTheDocument();
    rerender(<I18nProvider><ConfidenceBadge label="insufficient" /></I18nProvider>);
    expect(screen.getByText("Not found in your documents")).toBeInTheDocument();
    rerender(<I18nProvider><ConfidenceBadge label="n/a" /></I18nProvider>);
    expect(document.body.textContent).toBe("");
  });
  it("segmented control is accessible and selectable", async () => {
    const onChange = vi.fn();
    wrap(<Segmented label="Theme" value="a" onChange={onChange} options={[{ value: "a", label: "A" }, { value: "b", label: "B" }]} />);
    expect(screen.getByRole("radio", { name: "A" })).toBeChecked();
    await userEvent.click(screen.getByRole("radio", { name: "B" }));
    expect(onChange).toHaveBeenCalledWith("b");
  });
});
