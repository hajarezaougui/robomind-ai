import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";
import puppeteer from "puppeteer-core";

const here = path.dirname(fileURLToPath(import.meta.url));
const SAMPLES = process.env.SAMPLES ?? path.resolve(here, "../../data/sample_docs") + "/";
const SHOTS = process.env.SHOTS ?? path.join(os.tmpdir(), "robomind-shots");
fs.mkdirSync(SHOTS, { recursive: true });
/** CHROME_PATH=/path/to/chrome, or falls back to the Chromium bundled in @sparticuz/chromium. */
export async function launch() {
  const chromium = process.env.CHROME_PATH ? null : (await import("@sparticuz/chromium")).default;
  return puppeteer.launch({ args: [...(chromium?.args ?? []), "--no-sandbox"], executablePath: process.env.CHROME_PATH ?? (await chromium.executablePath()), headless: "shell" });
}
const BASE = process.env.BASE ?? "http://127.0.0.1:8771", S = SAMPLES;
const b = await launch();
const p = await b.newPage(); await p.setViewport({ width: 1280, height: 860 });
const errs = []; p.on("pageerror", e => errs.push(e.message)); p.on("console", m => m.type() === "error" && errs.push(m.text()));
const ok = (n, c, x = "") => { console.log(c ? "PASS" : "FAIL", n, x); if (!c) process.exitCode = 1; };
await p.goto(BASE + "/documents", { waitUntil: "networkidle0" });
await (await p.$('[data-testid="file-input"]')).uploadFile(S + "RA200_maintenance_manual.txt");
await p.waitForFunction(() => document.body.innerText.includes("Ready"), { timeout: 30000 });
await p.goto(BASE + "/assistant", { waitUntil: "networkidle0" });
ok("AI status shows Connected, no basic-mode banner", (await p.evaluate(() => document.body.innerText)).includes("Connected") && !(await p.evaluate(() => document.body.innerText)).includes("Basic answer mode"));
await p.type("textarea", "torque M8 bolts?"); await p.keyboard.press("Enter");
const seen = new Set();
const end = Date.now() + 20000; let chip = false;
while (Date.now() < end && !chip) {
  const t = await p.evaluate(() => { const el = document.querySelector("[aria-busy] .md-body"); return el ? el.textContent : ""; });
  if (t) seen.add(t.length);
  chip = !!(await p.$("button[title='RA200_maintenance_manual.txt']"));
  await new Promise(r => setTimeout(r, 40));
}
ok("answer streamed progressively (multiple partial lengths seen)", seen.size >= 3, `lengths=${[...seen].slice(0, 8)}`);
ok("final answer replaces stream and shows a clickable citation chip", chip);
await new Promise(r => setTimeout(r, 500));
const txt = await p.evaluate(() => document.body.innerText);
ok("final text correct and unit intact", txt.includes("24 N·m") && txt.includes("Well supported"));
await p.screenshot({ path: `${SHOTS}/llm-final.png` });
ok("no console/page errors", errs.length === 0, errs.join("|"));
await b.close();
