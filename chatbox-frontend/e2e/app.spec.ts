import { test, expect, type Page } from "@playwright/test";
import { resolve } from "node:path";
import { readFileSync } from "node:fs";
const recorded = JSON.parse(
  readFileSync(new URL("./recorded-answer.json", import.meta.url), "utf8"),
);

// UI transport fixtures replay an existing real-PDF evaluation. They are NOT new QA scores.
const sample = resolve(
  "../chatbox-backend/evaluation/real/documents/gdpr-data-subject-rights-excerpt-en.pdf",
);
const document = {
  id: "sample",
  name: "gdpr-rights-sample.pdf",
  chunks: 45,
  pages: 9,
};
const frame = (kind: string, value: unknown) =>
  `event: ${kind}\ndata: ${JSON.stringify(value)}\n\n`;
async function setup(page: Page) {
  let uploaded = false;
  await page.route("**/api/**", async (route) => {
    const path = new URL(route.request().url()).pathname;
    if (path === "/api/sessions")
      return route.fulfill({ json: { token: "browser-test-session" } });
    if (path === "/api/documents")
      return route.fulfill({ json: { documents: uploaded ? [document] : [] } });
    if (path === "/api/samples/gdpr.pdf")
      return route.fulfill({ path: sample, contentType: "application/pdf" });
    if (path === "/api/upload_pdf") {
      uploaded = true;
      return route.fulfill({ json: { ...document, duplicate: false } });
    }
    if (path === "/api/write/stream")
      return route.fulfill({
        contentType: "text/event-stream",
        body:
          frame("status", { phase: "checking" }) +
          frame("claim", { text: recorded.answer, sources: recorded.sources }) +
          frame("done", { reply: recorded.answer, sources: recorded.sources }),
      });
    return route.fulfill({
      status: 404,
      json: { detail: "Unknown test route" },
    });
  });
  await page.goto("/");
}

test("sample upload, answer, citation passage and restored history", async ({
  page,
}) => {
  await setup(page);
  await page
    .getByRole("button", { name: "Try sample PDF", exact: true })
    .click();
  await expect(
    page.getByText("gdpr-rights-sample.pdf (45 chunks)"),
  ).toBeVisible();
  await page
    .getByRole("textbox", { name: "Question", exact: true })
    .fill(recorded.question);
  await page.getByRole("button", { name: "Ask question", exact: true }).click();
  await expect(
    page.getByText("Answer complete.", { exact: true }),
  ).toBeVisible();
  await page
    .getByRole("button", { name: `Open source ${recorded.sources[0].id}` })
    .first()
    .click();
  await expect(
    page.getByRole("region", {
      name: `Source ${recorded.sources[0].id} passage`,
    }),
  ).toBeVisible();
  await page.screenshot({
    path: "test-results/answer-with-source.png",
    fullPage: true,
  });
  await page.reload();
  await expect(
    page.getByText(recorded.question, { exact: true }),
  ).toBeVisible();
});

test("stop leaves no completed assistant message", async ({ page }) => {
  await setup(page);
  await page
    .getByRole("button", { name: "Try sample PDF", exact: true })
    .click();
  await expect(
    page.getByText("gdpr-rights-sample.pdf (45 chunks)"),
  ).toBeVisible();
  await page.route("**/api/write/stream", async (route) => {
    await new Promise((resolve) => setTimeout(resolve, 1500));
    await route
      .fulfill({
        contentType: "text/event-stream",
        body: frame("done", {
          reply: recorded.answer,
          sources: recorded.sources,
        }),
      })
      .catch(() => {});
  });
  await page
    .getByRole("textbox", { name: "Question", exact: true })
    .fill(recorded.question);
  await page.getByRole("button", { name: "Ask question", exact: true }).click();
  await page.getByRole("button", { name: "Stop", exact: true }).click();
  await expect(page.getByRole("status")).toContainText("Stopped.");
  expect(
    await page.evaluate(() =>
      JSON.parse(localStorage.getItem("askmydocs-history") || "[]"),
    ),
  ).toEqual([]);
});

test("interrupted answer and server errors are visible", async ({ page }) => {
  await setup(page);
  await page
    .getByRole("button", { name: "Try sample PDF", exact: true })
    .click();
  await expect(
    page.getByText("gdpr-rights-sample.pdf (45 chunks)"),
  ).toBeVisible();
  await page.route("**/api/write/stream", (route) =>
    route.fulfill({
      contentType: "text/event-stream",
      body: frame("status", { phase: "checking" }),
    }),
  );
  await page
    .getByRole("textbox", { name: "Question", exact: true })
    .fill(recorded.question);
  await page.getByRole("button", { name: "Ask question", exact: true }).click();
  await expect(page.getByRole("alert")).toContainText("connection closed");
  await page.route("**/api/write/stream", (route) =>
    route.fulfill({
      status: 429,
      json: { detail: "Daily session quota reached (30 operations)." },
    }),
  );
  await page.getByRole("button", { name: "Ask question", exact: true }).click();
  await expect(page.getByRole("alert")).toContainText("quota reached");
});

test("small screen layout and expired session clear old evidence", async ({
  page,
}) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await setup(page);
  await page
    .getByRole("button", { name: "Try sample PDF", exact: true })
    .click();
  await expect(
    page.getByText("gdpr-rights-sample.pdf (45 chunks)"),
  ).toBeVisible();
  await page
    .getByRole("textbox", { name: "Question", exact: true })
    .fill(recorded.question);
  await page.getByRole("button", { name: "Ask question", exact: true }).click();
  await expect(
    page.getByText("Answer complete.", { exact: true }),
  ).toBeVisible();
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= window.innerWidth,
    ),
  ).toBe(true);
  await page.route("**/api/write/stream", (route) =>
    route.fulfill({ status: 401, json: { detail: "Session expired." } }),
  );
  await page
    .getByRole("textbox", { name: "Question", exact: true })
    .fill(recorded.question);
  await page.getByRole("button", { name: "Ask question", exact: true }).click();
  await expect(page.getByRole("alert")).toContainText("session expired");
  await expect(page.getByTestId("main-reply")).toHaveCount(0);
  expect(
    await page.evaluate(() =>
      JSON.parse(localStorage.getItem("askmydocs-history") || "[]"),
    ),
  ).toEqual([]);
});

test("a citation highlights only the text supporting its claim", async ({
  page,
}) => {
  await setup(page);
  await page
    .getByRole("button", { name: "Try sample PDF", exact: true })
    .click();
  await expect(
    page.getByText("gdpr-rights-sample.pdf (45 chunks)"),
  ).toBeVisible();
  const first = "The reply is due\nwithin one month.";
  const second = "It may be extended by two months.";
  const source = {
    id: "C1",
    document_id: "sample",
    page: 2,
    source: "gdpr-rights-sample.pdf",
    text: `${"Unrelated opening text.\n".repeat(60)}${first} ${second} End.`,
  };
  const claims = [
    { text: "Due in one month. [C1]", quote: first },
    { text: "Two more months are possible. [C1]", quote: second },
  ];
  await page.route("**/api/write/stream", (route) =>
    route.fulfill({
      contentType: "text/event-stream",
      body:
        claims
          .map(({ text, quote }, claim) =>
            frame("claim", {
              text,
              sources: [{ ...source, quotes: [{ claim, text: quote }] }],
            }),
          )
          .join("") +
        frame("done", {
          reply: claims.map(({ text }) => text).join("\n"),
          sources: [
            {
              ...source,
              quotes: claims.map(({ quote }, claim) => ({
                claim,
                text: quote,
              })),
            },
          ],
        }),
    }),
  );
  await page
    .getByRole("textbox", { name: "Question", exact: true })
    .fill("When is a reply due?");
  await page.getByRole("button", { name: "Ask question", exact: true }).click();
  const marks = page.locator("mark");
  const citations = page.getByRole("button", { name: "Open source C1" });
  await expect(marks).toHaveCount(2);
  await citations.nth(1).click();
  await expect(marks).toHaveText([second]);
  await expect(marks).toBeInViewport();
  await citations.nth(0).click();
  await expect(marks).toHaveText([first]);
  await page.getByRole("button", { name: "C1 · page 2" }).click();
  await expect(marks).toHaveCount(2);
});

test("earlier answers keep their sources, also after a reload", async ({
  page,
}) => {
  await setup(page);
  await page
    .getByRole("button", { name: "Try sample PDF", exact: true })
    .click();
  await expect(
    page.getByText("gdpr-rights-sample.pdf (45 chunks)"),
  ).toBeVisible();
  const sent: { history: object[] }[] = [];
  await page.route("**/api/write/stream", (route) => {
    const body = route.request().postDataJSON();
    sent.push(body);
    const text = `Answer to ${body.intent} [C1]`;
    const quote = `Passage for ${body.intent}`;
    const sources = [
      {
        id: "C1",
        document_id: "sample",
        page: sent.length,
        source: "gdpr-rights-sample.pdf",
        text: `Before. ${quote} After.`,
        quotes: [{ claim: 0, text: quote }],
      },
    ];
    return route.fulfill({
      contentType: "text/event-stream",
      body:
        frame("claim", { text, sources }) +
        frame("done", { reply: text, sources }),
    });
  });
  for (const question of ["first question", "second question"]) {
    await page
      .getByRole("textbox", { name: "Question", exact: true })
      .fill(question);
    await page
      .getByRole("button", { name: "Ask question", exact: true })
      .click();
    await expect(page.getByRole("heading", { name: question })).toBeVisible();
    await expect(page.locator("mark")).toHaveText(`Passage for ${question}`);
  }
  // Passages stay in the browser instead of being sent back with the history.
  expect(sent[1].history).toEqual([
    { role: "user", content: "first question" },
    { role: "assistant", content: "Answer to first question [C1]" },
  ]);
  const mark = page.locator("mark");
  await page.getByRole("button", { name: /^first question/ }).click();
  await page.getByRole("button", { name: "Open source C1" }).click();
  await expect(mark).toHaveText("Passage for first question");
  await page.reload();
  await expect(mark).toHaveText("Passage for second question");
  await page.getByRole("button", { name: /^first question/ }).click();
  await expect(mark).toHaveText("Passage for first question");
  await expect(
    page.getByText("1 claim checked against 1 passage"),
  ).toBeVisible();
});

test("a flagged document shows a warning and a summary shows its sources", async ({
  page,
}) => {
  await setup(page);
  await page.route("**/api/documents", (route) =>
    route.fulfill({
      json: {
        documents: [{ ...document, flagged_pages: [3], ocr_pages: [2, 3] }],
      },
    }),
  );
  const text = "Replies are due in one month. [C1]";
  const sources = [
    {
      id: "C1",
      document_id: "sample",
      page: 2,
      source: "gdpr-rights-sample.pdf",
      text: "Replies are due in one month.",
      quotes: [{ claim: 0, text: "Replies are due in one month." }],
    },
  ];
  await page.route("**/api/summarize/stream", (route) =>
    route.fulfill({
      contentType: "text/event-stream",
      body:
        frame("claim", { text, sources }) +
        frame("done", { reply: text, sources, covered_chunks: 45 }),
    }),
  );
  await page.reload();
  await expect(page.getByText(/Page 3 has text that looks like/)).toBeVisible();
  await expect(
    page.getByText(/2 scanned pages were read with OCR/),
  ).toBeVisible();
  await page.getByRole("button", { name: "Summarize PDF" }).click();
  await expect(
    page.getByText("1 claim checked against 1 passage"),
  ).toBeVisible();
  await page.getByRole("button", { name: "Open source C1" }).click();
  await expect(page.locator("mark")).toHaveText(
    "Replies are due in one month.",
  );
});

test("the sample PDF can be previewed before and after loading it", async ({
  page,
}) => {
  await setup(page);
  const preview = page.getByRole("link", { name: /Preview sample PDF/ });
  await expect(preview).toHaveAttribute("href", "/api/samples/gdpr.pdf");
  await expect(preview).toHaveAttribute("target", "_blank");
  await page
    .getByRole("button", { name: "Try sample PDF", exact: true })
    .click();
  await expect(
    page.getByRole("link", { name: "gdpr-rights-sample.pdf" }),
  ).toHaveAttribute("href", "/api/samples/gdpr.pdf");
});
