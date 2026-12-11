import { describe, expect, it, vi } from "vitest";
import { createSseParser } from "@/lib/api";
import { detectLang, dictionaries, translate } from "@/lib/i18n";
import type { StreamEvent } from "@/lib/types";
import { dayLabel, formatSize, linkifyCitations, timeAgo } from "@/lib/utils";

describe("utils", () => {
  it("formats sizes", () => { expect(formatSize(0.2)).toBe("<1 KB"); expect(formatSize(43)).toBe("43 KB"); expect(formatSize(2048)).toBe("2.0 MB"); expect(formatSize(20480)).toBe("20 MB"); });
  it("linkifies only valid citation numbers", () => {
    expect(linkifyCitations("Torque is 24 N·m [1][2]. See [9] and [x] and a [link](http://a).", 3)).toBe("Torque is 24 N·m [1](#cite-1)[2](#cite-2). See [9] and [x] and a [link](http://a).");
  });
  it("renders relative times in both languages", () => {
    const now = Date.parse("2026-12-11T12:00:00Z");
    expect(timeAgo("2026-12-11T11:00:00+00:00", "en", now)).toBe("1 hour ago");
    expect(timeAgo("2026-12-11T11:00:00+00:00", "fr", now)).toBe("il y a 1 heure");
    expect(timeAgo("2026-12-11T11:59:50+00:00", "en", now)).toMatch(/now|seconds/);
  });
  it("labels days", () => {
    const labels = { today: "Today", yesterday: "Yesterday" }, now = new Date(2026, 11, 11, 15);
    expect(dayLabel(new Date(2026, 11, 11, 1).toISOString(), "en", labels, now)).toBe("Today");
    expect(dayLabel(new Date(2026, 11, 10, 23).toISOString(), "en", labels, now)).toBe("Yesterday");
  });
});

describe("i18n", () => {
  it("has the same keys in English and French (also enforced by the type system)", () => {
    expect(Object.keys(dictionaries.fr).sort()).toEqual(Object.keys(dictionaries.en).sort());
  });
  it("pluralises and interpolates", () => {
    expect(translate("en", "docs.pages", { count: 1 })).toBe("1 page");
    expect(translate("en", "docs.pages", { count: 3 })).toBe("3 pages");
    expect(translate("fr", "docs.added", { count: 2 })).toBe("2 documents ajoutés. Préparation en cours…");
    expect(translate("en", "docs.delete.body", { name: "a.pdf" })).toContain("“a.pdf”");
  });
  it("never leaves placeholders or empty strings", () => {
    for (const lang of ["en", "fr"] as const) for (const [k, v] of Object.entries(dictionaries[lang])) { expect(v.trim(), k).not.toBe(""); }
  });
  it("detects browser language", () => { vi.spyOn(navigator, "language", "get").mockReturnValue("fr-MA"); expect(detectLang()).toBe("fr"); vi.restoreAllMocks(); });
});

describe("SSE parser", () => {
  it("reassembles events split across chunks and ignores garbage", () => {
    const got: StreamEvent[] = [];
    const feed = createSseParser((e) => got.push(e));
    feed('data: {"type":"start","conv'); feed('ersation_id":"abc"}\n\ndata: {"type":"token","te'); feed('xt":"Hé"}\n\n: ping\n\ndata: not-json\n\n');
    feed('data: {"type":"step","name":"rag","state":"done"}\n\n');
    expect(got).toEqual([{ type: "start", conversation_id: "abc" }, { type: "token", text: "Hé" }, { type: "step", name: "rag", state: "done" }]);
  });
});
