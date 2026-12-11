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
const BASE = process.env.BASE ?? "http://127.0.0.1:8770";
const S = SAMPLES;
const shot = async (p, n) => { await new Promise((r) => setTimeout(r, 600)); return p.screenshot({ path: `${SHOTS}/${n}.png` }); };
const results = []; const ok = (name, cond, extra = "") => { results.push([cond, name, extra]); console.log(cond ? "PASS" : "FAIL", name, extra); };
const browser = await launch();
const page = await browser.newPage();
const errors = [];
page.on("console", (m) => { if (m.type() === "error") errors.push("console: " + m.text()); });
page.on("pageerror", (e) => errors.push("pageerror: " + e.message));
const text = () => page.evaluate(() => document.body.innerText);
const waitText = (t, timeout = 30000) => page.waitForFunction((t) => document.body.innerText.includes(t), { timeout }, t);
const clickText = async (sel, t) => { const h = await page.evaluateHandle((sel, t) => [...document.querySelectorAll(sel)].find((e) => e.innerText.trim().includes(t)), sel, t); await h.asElement().click(); };

await page.setViewport({ width: 1440, height: 900 });
await page.goto(BASE + "/", { waitUntil: "networkidle0" });
await waitText("Get started in three steps");
ok("dashboard empty state shows onboarding", true); await shot(page, "01-dashboard-empty");

await clickText("nav a", "AI Assistant"); await waitText("What would you like to know?");
ok("assistant usable with NO documents (composer enabled, friendly notice)", !(await page.$eval("textarea", (e) => e.disabled)) && (await text()).includes("No documents yet"));
await page.type("textarea", "What is a servo motor?"); await page.keyboard.press("Enter");
await waitText("haven't added any documents", 15000);
ok("no-documents answer explains what to do (no crash, no raw error)", !/Traceback|undefined|\[object/.test(await text()));
await shot(page, "00-assistant-no-docs");
await clickText("nav a", "My Documents"); await waitText("Drop files here");
const input = await page.$('[data-testid="file-input"]');
fs.writeFileSync(path.join(os.tmpdir(), "bad.exe"), "MZ"); fs.writeFileSync(path.join(os.tmpdir(), "broken.pdf"), "%PDF-1.4 garbage");
await input.uploadFile(S + "RA200_maintenance_manual.txt", S + "NavBot_N5_troubleshooting.docx", S + "SM40_guide_servo_fr.pdf", S + "Dossier_technique_JetArm_demo.pdf", path.join(os.tmpdir(), "broken.pdf"), path.join(os.tmpdir(), "bad.exe"));
await waitText("isn't supported", 10000);
ok("unsupported file rejected client-side with friendly message", (await text()).includes("bad.exe"));
await page.waitForFunction(() => document.body.innerText.split("Ready").length - 1 >= 4, { timeout: 40000 });
await waitText("Failed");
const t1 = await text();
ok("3 documents reach Ready, corrupt PDF shows Failed", t1.includes("broken.pdf") && t1.includes("doesn't look like a valid PDF"));
ok("no raw errors in documents page", !/Traceback|\[object|undefined|pypdf/.test(t1), "");
await shot(page, "02-documents");

await page.type('input[aria-label="Search documents"]', "navbot");
await new Promise((r) => setTimeout(r, 300));
const rows = await page.$$eval("ul.divide-y > li", (l) => l.length);
ok("search filters list to 1 document", rows === 1, `rows=${rows}`);
await page.click('button[aria-label="Delete broken.pdf"]').catch(() => {});
await page.$eval('input[aria-label="Search documents"]', (e) => { e.value = ""; e.dispatchEvent(new Event("input", { bubbles: true })); });
await page.click('input[aria-label="Search documents"]'); await page.keyboard.type("broken");
await new Promise((r) => setTimeout(r, 300));
await page.click('button[aria-label="Delete broken.pdf"]');
await waitText("Delete this document?"); await clickText("[role=dialog] button", "Delete"); await waitText("Document deleted.");
ok("delete with confirmation works", true);

// ---- assistant
await page.goto(BASE + "/assistant", { waitUntil: "networkidle0" });
await waitText("What would you like to know?"); await shot(page, "03-assistant-empty");
const ta = "textarea";
await page.type(ta, "What is the torque for M8 base bolts on the RA-200?"); await page.keyboard.press("Enter");
await page.waitForSelector("button[title='RA200_maintenance_manual.txt']", { timeout: 30000 });
await new Promise((r) => setTimeout(r, 600));
const t2 = await text();
ok("answer contains the right value and citation chip", t2.includes("24") && t2.includes("RA200_maintenance_manual.txt"));
ok("friendly confidence label shown, no raw numbers/model names", /Well supported|Partly supported/.test(t2) && !/hashing|MiniLM|lexical|rerank|embedding/i.test(t2));
await page.click("button[title='RA200_maintenance_manual.txt']"); await waitText("Open document");
ok("clicking a citation opens the passage drawer", (await text()).includes("Base mounting bolts M8"));
await shot(page, "04-citation-drawer"); await page.keyboard.press("Escape");
await clickText("button", "How I got this answer"); await waitText("Checked the facts");
ok("friendly agent timeline visible", (await text()).includes("Searched your documents")); await shot(page, "05-assistant-answer");

await page.type(ta, "Quel est le courant de crête du SM-40 ?"); await page.keyboard.press("Enter");
await page.waitForFunction(() => document.body.innerText.includes("D'après les documents"), { timeout: 30000 });
ok("French question answered in French", true);
await page.type(ta, "Quel est le nom du robot ?"); await page.keyboard.press("Enter");
await page.waitForFunction(() => document.body.innerText.includes("Nom du robot Hiwonder JetArm"), { timeout: 30000 });
ok("reported bug fixed: 'Quel est le nom du robot ?' finds Hiwonder JetArm", !(await text()).split("Quel est le nom du robot ?")[1].includes("Introuvable dans vos documents"));
await page.type(ta, "resume le document"); await page.keyboard.press("Enter");
await page.waitForFunction(() => document.body.innerText.includes("Fonctionnalités principales"), { timeout: 30000 });
ok("reported bug fixed: 'resume le document' summarises instead of refusing", true);
await page.type(ta, "Who won the 2022 world cup?"); await page.keyboard.press("Enter");
await waitText("couldn't find enough supporting information");
ok("off-topic question abstains with friendly message", (await text()).includes("Not found in your documents"));
const urlHasConv = page.url().includes("?c=");
ok("conversation id stored in URL and listed in history", urlHasConv && (await text()).includes("What is the torque"));

// follow-up on a scoped doc
await clickText("button", "All documents"); await waitText("Search in");
await clickText("[role=dialog] label", "SM40"); await clickText("[role=dialog] button", "Apply");
ok("scope chip updates", (await text()).includes("1 document")); await shot(page, "06-assistant-history");

// ---- activity, settings
await page.goto(BASE + "/activity", { waitUntil: "networkidle0" }); await waitText("Asked a question");
await clickText("button", "See how it was answered"); await waitText("Searched your documents");
ok("activity timeline lists real events with expandable steps", (await text()).includes("Document added")); await shot(page, "07-activity");
await page.goto(BASE + "/settings", { waitUntil: "networkidle0" }); await waitText("Answer language");
await clickText("[role=radio]", "Dark"); await clickText("[role=radio]", "Short"); await waitText("Saved");
ok("settings saved to server + dark theme applied", await page.evaluate(() => document.documentElement.classList.contains("dark")));
await shot(page, "08-settings-dark");
await page.goto(BASE + "/", { waitUntil: "networkidle0" }); await waitText("Documents ready"); await shot(page, "09-dashboard-dark");
const dash = await text(); ok("dashboard shows real question count", /Questions asked/.test(dash) && /\b[5-9]\b/.test(dash));
await clickText("nav a", "Settings"); await waitText("Interface language"); await clickText("[role=radio]", "Français"); await waitText("Réglages");
ok("interface switches to French", true); await shot(page, "10-settings-fr");

// ---- responsive
for (const [name, w, h] of [["tablet", 820, 1180], ["mobile", 390, 844]]) {
  await page.setViewport({ width: w, height: h, isMobile: name === "mobile", hasTouch: name === "mobile" });
  for (const [p, n] of [["/", "dashboard"], ["/documents", "documents"], ["/assistant", "assistant"]]) {
    await page.goto(BASE + p, { waitUntil: "networkidle0" }); await new Promise((r) => setTimeout(r, 400));
    const overflow = await page.evaluate((w_) => document.documentElement.scrollWidth > w_ + 1 || document.body.scrollWidth > w_ + 1, w);
    ok(`${name} ${n}: no horizontal overflow`, !overflow); await shot(page, `${name}-${n}`);
  }
}
ok("no console or page errors during the whole session", errors.length === 0, errors.slice(0, 3).join(" | "));
await browser.close();
const failed = results.filter((r) => !r[0]); console.log(`\n${results.length - failed.length}/${results.length} checks passed`); process.exit(failed.length ? 1 : 0);
