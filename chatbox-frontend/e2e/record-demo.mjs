// Explicitly labelled silent replay, using the existing real-PDF g16 evaluation (reports/guardrails/qa.json).
import { chromium } from "playwright";
import { createServer } from "vite";
import { readFileSync, mkdirSync, renameSync } from "node:fs";
import { resolve } from "node:path";
process.env.VITE_API_URL = "/api";
const output = resolve("../docs/portfolio");
mkdirSync(output, { recursive: true });
const recorded = JSON.parse(
  readFileSync(new URL("./recorded-answer.json", import.meta.url), "utf8"),
);
const sample = resolve(
  "../chatbox-backend/evaluation/real/documents/gdpr-data-subject-rights-excerpt-en.pdf",
);
const server = await createServer({
  server: { host: "127.0.0.1", port: 5176, strictPort: true },
});
await server.listen();
const browser = await chromium.launch();
const context = await browser.newContext({
  viewport: { width: 1440, height: 1000 },
  recordVideo: { dir: output, size: { width: 1440, height: 1000 } },
});
const page = await context.newPage();
const video = page.video();
let uploaded = false,
  slow = false;
const frame = (kind, data) =>
  `event: ${kind}\ndata: ${JSON.stringify(data)}\n\n`;
// One event per checked claim, each with only its own quotes, as the backend sends them.
const claims = recorded.answer.split("\n").map((text, claim) => ({
  text,
  sources: recorded.sources
    .map((source) => ({
      ...source,
      quotes: source.quotes.filter((quote) => quote.claim === claim),
    }))
    .filter((source) => source.quotes.length),
}));
const api = async (route) => {
  const path = new URL(route.request().url()).pathname;
  if (path.endsWith("/sessions"))
    return route.fulfill({ json: { token: "demo-replay" } });
  if (path.endsWith("/documents"))
    return route.fulfill({
      json: {
        documents: uploaded
          ? [{ id: "sample", name: "gdpr-rights-sample.pdf", chunks: 44 }]
          : [],
      },
    });
  if (path.endsWith("/samples/gdpr.pdf"))
    return route.fulfill({ path: sample, contentType: "application/pdf" });
  if (path.endsWith("/upload_pdf")) {
    uploaded = true;
    return route.fulfill({
      json: {
        id: "sample",
        name: "gdpr-rights-sample.pdf",
        chunks: 44,
        duplicate: false,
      },
    });
  }
  if (path.endsWith("/write/stream")) {
    if (slow) await new Promise((resolve) => setTimeout(resolve, 6000));
    return route
      .fulfill({
        contentType: "text/event-stream",
        body:
          frame("status", { phase: "checking" }) +
          claims.map((claim) => frame("claim", claim)).join("") +
          frame("done", { reply: recorded.answer, sources: recorded.sources }),
      })
      .catch(() => {});
  }
  return route.fulfill({ status: 404 });
};
await page.route("**/api/**", api);
const pause = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
async function caption(text) {
  await page.evaluate((text) => {
    let banner = document.getElementById("demo-caption");
    if (!banner) {
      banner = document.createElement("div");
      banner.id = "demo-caption";
      Object.assign(banner.style, {
        position: "fixed",
        bottom: "0",
        left: "0",
        right: "0",
        zIndex: "9999",
        background: "#0f172a",
        color: "white",
        padding: "16px 28px",
        fontSize: "18px",
        lineHeight: "1.5",
        whiteSpace: "pre-line",
      });
      document.body.appendChild(banner);
    }
    banner.textContent =
      "RECORDED-RESPONSE WALKTHROUGH · silent · no live model calls\n" + text;
  }, text);
}
try {
  await page.goto("http://127.0.0.1:5176");
  await caption(
    "AskMyDocs — upload a PDF, ask a question, inspect its supporting passage.\nThis video replays the saved g16 answer; upload/index responses are UI fixtures.",
  );
  await pause(12000);
  await page
    .getByRole("button", { name: "Try sample PDF", exact: true })
    .click();
  await caption(
    "1. Try the retained 9-page GDPR excerpt. Both evaluation PDFs remain in the repository.\nUploads show byte progress, then a separate reading/indexing state.",
  );
  await pause(18000);
  await page
    .getByRole("textbox", { name: "Question", exact: true })
    .fill(recorded.question);
  await caption(
    "2. In a live request, retrieval selects passages and a second model call checks each proposed fact.\nOnly claims passing citation, quote and number checks enter the stream.",
  );
  await pause(12000);
  await page.getByRole("button", { name: "Ask question", exact: true }).click();
  await page.getByText("Answer complete.", { exact: true }).waitFor();
  await page.getByTestId("main-reply").scrollIntoViewIfNeeded();
  await pause(15000);
  await page
    .getByRole("button", { name: `Open source ${recorded.sources[0].id}` })
    .first()
    .click();
  // The README screenshot comes from a separate 2x page without the caption,
  // restored from the same browser history.
  const still = await browser.newContext({
    viewport: { width: 1440, height: 860 },
    deviceScaleFactor: 2,
    storageState: await context.storageState(),
  });
  const stillPage = await still.newPage();
  await stillPage.route("**/api/**", api);
  await stillPage.goto("http://127.0.0.1:5176");
  await stillPage.getByText("(44 chunks)").waitFor();
  await stillPage
    .getByRole("button", { name: `Open source ${recorded.sources[0].id}` })
    .first()
    .click();
  await stillPage.evaluate(() => document.fonts.ready);
  await stillPage.screenshot({
    path: resolve(output, "answer-with-source.png"),
    animations: "disabled",
  });
  await still.close();
  await caption(
    "3. Open a citation to inspect the filename, PDF page and the highlighted supporting text.\nThese checks reduce unsupported answers; they do not prove every answer is correct.",
  );
  await pause(22000);
  await page.reload();
  await caption(
    "4. Reload: history stays in this browser. Documents belong to an anonymous 24-hour session.\nThis is browser history, not account-based long-term memory.",
  );
  await pause(15000);
  slow = true;
  await page
    .getByRole("textbox", { name: "Question", exact: true })
    .fill(recorded.question);
  await page.getByRole("button", { name: "Ask question", exact: true }).click();
  await page.getByRole("button", { name: "Stop", exact: true }).click();
  await caption(
    "5. Stop closes the stream and prevents later model steps. A provider call already sent may still finish.\nDelivery includes offline tests, Docker volumes, readiness and backup/rollback scripts.",
  );
  await pause(14000);
  await caption(
    "The latest saved run matched expected phrases for 35/36 answerable questions and refused 4/4 unanswerable ones.\nThis small development set is not independently reviewed answer accuracy. See the evaluation reports.",
  );
  await pause(12000);
} finally {
  await context.close();
  renameSync(await video.path(), resolve(output, "demo.webm"));
  await browser.close();
  await server.close();
}
console.log(
  "Saved docs/portfolio/demo.webm (about 2 minutes, recorded-response walkthrough).",
);
