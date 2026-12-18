import {
  test,
  expect,
  type Page,
  type Browser,
  type TestInfo,
} from "@playwright/test";
import { execFileSync } from "node:child_process";
import { resolve } from "node:path";
import { readFileSync } from "node:fs";

test("author submits, administrator routes and editor checks a PDF", async ({
  page,
  browser,
}, info) => {
  await reviewRound(page, browser, info, false);
});
test("editor checks reporting and compares a revision with its original", async ({
  page,
  browser,
}, info) => {
  await reviewRound(page, browser, info, true);
});
async function reviewRound(
  page: Page,
  browser: Browser,
  info: TestInfo,
  revise: boolean,
) {
  test.setTimeout(420000);
  const backend = resolve("../backend");
  const python = resolve(
    backend,
    process.platform === "win32"
      ? ".venv/Scripts/python.exe"
      : ".venv/bin/python",
  );
  const actors = JSON.parse(
    execFileSync(python, ["tests/browser_fixture.py"], {
      cwd: backend,
      encoding: "utf8",
      env: { ...process.env, PYTHONPATH: backend, PEERLENS_TEST: "1" },
    }),
  );
  async function login(tab: Page, role: string) {
    await tab.goto("/login");
    await tab.getByLabel("Email address").fill(actors[role]);
    await tab.getByLabel("Password", { exact: true }).fill(actors.password);
    await tab.getByRole("button", { name: "Sign in" }).click();
    await expect(tab.getByText("Welcome, Browser")).toBeVisible();
    if (role !== "author") {
      await tab.getByRole("combobox", { name: "Workspace" }).selectOption(role);
      await expect(
        tab.getByRole("combobox", { name: "Workspace" }),
      ).toHaveValue(role);
    }
  }
  await login(page, "author");
  await page.getByText("Open my manuscripts").click();
  await page.getByRole("button", { name: "New manuscript" }).click();
  await page
    .getByLabel("Title", { exact: true })
    .fill("Synthetic extraction fixture");
  await page
    .getByLabel("Abstract", { exact: true })
    .fill("Verifying page order and source coordinates.");
  await page.getByLabel("Keywords").fill("testing, layout");
  await page
    .getByLabel("Affiliation", { exact: true })
    .fill("Synthetic institute");
  await page.getByLabel("Machine Learning", { exact: true }).check();
  await page.getByText("Save draft", { exact: true }).click();
  await expect(
    page.getByRole("heading", { name: "Synthetic extraction fixture" }),
  ).toBeVisible();
  await page.reload();
  await page.getByLabel("Choose PDF").setInputFiles({
    name: "example.pdf",
    mimeType: "application/pdf",
    buffer: Buffer.from(actors.pdf, "base64"),
  });
  await page.getByRole("button", { name: "Upload PDF" }).click();
  await expect(page.getByText("PDF validated", { exact: false })).toBeVisible({
    timeout: 75000,
  });
  await page.screenshot({ path: info.outputPath("draft.png"), fullPage: true });
  await page.setViewportSize({ width: 360, height: 760 });
  expect(
    await page.evaluate(() => document.documentElement.scrollWidth),
  ).toBeLessThanOrEqual(360);
  await page.screenshot({
    path: info.outputPath("draft-mobile.png"),
    fullPage: true,
  });
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.getByRole("button", { name: "Submit manuscript" }).click();
  await page.getByText("Confirm submission").click();
  await expect(
    page.getByText("Your submission is locked", { exact: false }),
  ).toBeVisible();
  const id = page.url().split("/").pop()!;
  const admin = await browser.newPage();
  await login(admin, "admin");
  await admin.getByRole("link", { name: "Editor routing" }).click();
  const row = admin.locator("form").filter({ hasText: id });
  await row.getByLabel("Handling editor").selectOption(actors.editorId);
  await row.getByRole("button", { name: "Assign", exact: true }).click();
  await expect(row.getByRole("button", { name: "Reassign" })).toBeVisible();
  await admin.close();
  const editorSession = await browser.newContext();
  const editor = await editorSession.newPage();
  const keyWarnings: string[] = [];
  editor.on("console", (entry) => {
    if (entry.text().includes("two children with the same key"))
      keyWarnings.push(entry.text());
  });
  await login(editor, "editor");
  if (revise) {
    await editor.getByRole("button", { name: "View report" }).click();
    const reportFile = editor.waitForEvent("download");
    await editor.getByRole("link", { name: "Export filtered JSON" }).click();
    const report = JSON.parse(
      readFileSync(await (await reportFile).path(), "utf-8"),
    );
    expect(report.total).toBeGreaterThan(0);
    expect(report.items).toHaveLength(report.total);
    await editor
      .locator(".editor-stats")
      .screenshot({ path: info.outputPath("editor-analytics.png") });
    await editor.getByLabel("Search title").fill("Unmatched title!");
    await editor.getByRole("button", { name: "Apply filters" }).click();
    await expect(
      editor.getByText("No assigned submissions match these filters."),
    ).toBeVisible();
  }
  await editor.getByRole("link", { name: "Open assigned manuscripts" }).click();
  await editor.getByText("Synthetic extraction fixture").click();
  await editor.getByText("Start screening").click();
  await editor.getByRole("checkbox").check();
  await editor.getByRole("button", { name: "Extract text" }).click();
  await expect(
    editor.getByRole("heading", { name: "Extracted text" }),
  ).toBeVisible({ timeout: 75000 });
  await expect(editor.getByText("1. Methods", { exact: true })).toBeVisible();
  const desk = editor.getByRole("region", { name: "Editorial analysis" });
  if (revise) {
    await desk.getByText("Reporting checklist").click();
    await expect(desk.getByText("Reporting completeness")).toBeVisible();
    await desk.getByLabel("Study profile").selectOption("conceptual");
    await expect(desk.getByText(/of 1 applicable point/)).toBeVisible();
    const hardware = desk
      .locator("details.desk-row")
      .filter({ hasText: "Hardware" });
    await hardware.getByText("Hardware", { exact: true }).click();
    await hardware.getByText("Record assessment").click();
    await hardware
      .getByLabel("Reason for this assessment")
      .fill("No hardware experiment in this example.");
    await hardware.getByText("Save assessment").click();
    await expect(hardware.getByText("Editor · Not Applicable")).toBeAttached();
    await editor.setViewportSize({ width: 360, height: 760 });
    expect(
      await editor.evaluate(() => document.documentElement.scrollWidth),
    ).toBeLessThanOrEqual(360);
    await desk.screenshot({ path: info.outputPath("reporting-mobile.png") });
    await editor.setViewportSize({ width: 1440, height: 900 });
    await desk.getByText("Reporting checklist").click();
  }
  await editor.getByRole("button", { name: "Build search index" }).click();
  await expect(
    editor.getByText("Indexed locally", { exact: false }),
  ).toBeVisible({ timeout: 65000 });
  await editor.getByLabel("Search this version").fill("ruled table");
  await editor.getByRole("button", { name: "Search passages" }).click();
  await expect(
    editor.getByRole("link", { name: "Methodology · Page 1" }),
  ).toBeVisible();
  const reviewer = await browser.newPage();
  await login(reviewer, "reviewer");
  await reviewer.getByText("Edit profile").click();
  await reviewer.getByRole("button", { name: "Add affiliation" }).click();
  await reviewer
    .getByLabel("Institution", { exact: true })
    .fill("Other browser institute");
  await reviewer.getByLabel("Start date").fill("2020-01-01");
  await reviewer.getByText("Save profile").click();
  await expect(reviewer.getByText("Welcome, Browser")).toBeVisible();
  await reviewer.getByRole("link", { name: "My expertise" }).click();
  await reviewer
    .getByLabel("Research interests")
    .fill("Multilingual document retrieval");
  await reviewer.getByLabel("Expertise tags").fill("Search, ranking, layout");
  await reviewer.getByRole("button", { name: "Save expertise" }).click();
  await expect(reviewer.getByText("Expertise saved")).toBeVisible();
  await reviewer
    .getByLabel("Publication title")
    .fill("Synthetic browser exercise");
  await reviewer.getByLabel("Published (optional)").fill("2018-01-01");
  await reviewer.getByLabel("Publication source").fill("Synthetic fixture");
  await reviewer.getByRole("button", { name: "Add publication" }).click();
  await expect(reviewer.getByText("Synthetic browser exercise")).toBeVisible();
  await reviewer.getByLabel("List me in the editor directory").check();
  await reviewer.getByRole("button", { name: "Save availability" }).click();
  await expect(reviewer.getByText("Listed for editors")).toBeVisible();
  await reviewer.getByRole("button", { name: "Build search index" }).click();
  await expect(
    reviewer.getByText("Indexed locally", { exact: false }),
  ).toBeVisible({ timeout: 65000 });
  await reviewer.screenshot({
    path: info.outputPath("reviewer.png"),
    fullPage: true,
  });
  await reviewer.setViewportSize({ width: 360, height: 760 });
  expect(
    await reviewer.evaluate(() => document.documentElement.scrollWidth),
  ).toBeLessThanOrEqual(360);
  const directory = await editor.context().newPage();
  await directory.goto("/reviewers");
  const entry = directory
    .locator("article")
    .filter({ hasText: actors.reviewerName });
  await entry.getByRole("button", { name: /View publications/ }).click();
  await entry.getByText("Verify authorship").click();
  await entry
    .getByLabel("Verification source")
    .fill("Synthetic browser source");
  await entry.getByRole("button", { name: "Confirm authorship" }).click();
  await expect(
    entry.getByText("Verified by editor", { exact: false }),
  ).toBeVisible();
  await directory.close();
  const shortlist = editor.getByRole("region", { name: "Reviewer shortlist" });
  await shortlist.getByText("Adjust hybrid weights").click();
  await shortlist.getByLabel("Profile %").fill("50");
  await expect(
    shortlist.getByRole("button", { name: "Rank reviewers" }),
  ).toBeDisabled();
  await shortlist.getByRole("button", { name: "Restore defaults" }).click();
  await shortlist.getByLabel("Show up to").fill("50");
  await shortlist.getByRole("button", { name: "Rank reviewers" }).click();
  await expect(
    shortlist.getByText(actors.reviewerName, { exact: false }).first(),
  ).toBeVisible({ timeout: 65000 });
  const match = shortlist
    .locator("article")
    .filter({ hasText: actors.reviewerName })
    .first();
  const downloadPromise = editor.waitForEvent("download");
  await shortlist.getByRole("link", { name: "Export full scores" }).click();
  const download = await downloadPromise;
  const exported = JSON.parse(readFileSync(await download.path(), "utf-8"));
  const candidate = exported.candidates.find(
    (r: { name: string }) => r.name === actors.reviewerName,
  );
  const contributions = Object.values(candidate.features.contributions) as (
    number | null
  )[];
  expect(candidate.scores.D).toBeCloseTo(
    contributions.reduce<number>((sum, x) => sum + (x ?? 0), 0),
    12,
  );
  await match.getByText("How this reviewer scored").click();
  await expect(match.getByText("Hybrid score")).toBeVisible();
  await match.getByText("How tag coverage is weighted").click();
  await expect(match.getByText(/layout · .* · Matched/)).toBeVisible();
  await expect(
    match.getByText("Synthetic browser exercise", { exact: false }),
  ).toBeVisible();
  await editor.setViewportSize({ width: 360, height: 760 });
  expect(
    await editor.evaluate(() => document.documentElement.scrollWidth),
  ).toBeLessThanOrEqual(360);
  await shortlist.screenshot({ path: info.outputPath("ranking-mobile.png") });
  await editor.setViewportSize({ width: 1440, height: 900 });
  await shortlist.screenshot({ path: info.outputPath("ranking.png") });
  await shortlist.getByLabel("Ranking method").selectOption("A");
  await expect(
    shortlist.getByText("Shared declared terms", { exact: false }).first(),
  ).toBeVisible();
  await editor.screenshot({
    path: info.outputPath("extraction.png"),
    fullPage: true,
  });
  const comparison = editor.getByRole("region", { name: "Passage comparison" });
  await comparison.getByText("Add an authorized excerpt").click();
  await comparison.getByLabel("Source title").fill("Synthetic comparison text");
  await comparison.getByLabel("Source reference").fill("Browser test");
  await comparison.getByLabel("Source section").fill("Methods");
  await comparison.getByLabel("Source page").fill("4");
  await comparison
    .getByLabel("Source passage")
    .fill("The fixture uses a ruled table.");
  await comparison.getByLabel("Permission or license").fill("Original fixture");
  await comparison.getByRole("checkbox").check();
  await comparison.getByText("Save excerpt").click();
  await comparison.getByRole("button", { name: "Compare passages" }).click();
  await expect(comparison.locator("mark").first()).toContainText("ruled table");
  const exportedReport = editor.waitForEvent("download");
  await comparison.getByText("Download comparison report").click();
  const output = JSON.parse(
    readFileSync(await (await exportedReport).path(), "utf-8"),
  );
  expect(output.covered).toBeGreaterThan(0);
  await comparison.getByText("Add an authorized excerpt").click();
  await comparison.screenshot({ path: info.outputPath("comparison.png") });
  const checks = editor.getByRole("region", {
    name: "Conflict checks and invitations",
  });
  await checks
    .getByLabel("Inspect reviewer")
    .selectOption({ label: actors.reviewerName });
  await checks.getByText("Add relationship evidence").click();
  await checks.getByLabel("Relationship type").selectOption("project");
  await checks
    .getByLabel("Work, project or relationship")
    .fill("Synthetic project");
  await checks.getByLabel("Evidence source").fill("Synthetic register");
  await checks.getByRole("checkbox").check();
  await checks.getByText("Save relationship").click();
  await expect(checks.getByText("potential · Shared project")).toBeVisible();
  await checks.getByLabel("Investigation outcome").selectOption("clear");
  await checks
    .getByLabel("Evidence and rationale")
    .fill("Fixture records confirm separate teams");
  await checks.screenshot({ path: info.outputPath("conflict.png") });
  await checks.getByText("Record decision").click();
  await expect(
    checks.getByText("Decision recorded.", { exact: false }),
  ).toBeVisible();
  await shortlist.getByRole("button", { name: "Rank reviewers" }).click();
  await checks.getByText("Invite this reviewer").click();
  const future = (days: number) =>
    new Date(Date.now() + days * 86400000).toISOString().slice(0, 16);
  await checks.getByLabel("Respond by").fill(future(2));
  await checks.getByLabel("Review due").fill(future(10));
  await checks.getByRole("button", { name: "Send invitation" }).click();
  await expect(
    checks.getByText("Invitation sent.", { exact: false }),
  ).toBeVisible();
  await reviewer.goto("/invitations");
  await expect(reviewer.getByText("Accept invitation")).toBeVisible();
  await expect(reviewer.getByText("Open assigned PDF")).toHaveCount(0);
  await reviewer
    .getByLabel("I have checked for conflicts", { exact: false })
    .check();
  await reviewer.getByText("Accept invitation").click();
  const assigned = reviewer.getByRole("link", { name: "Open assigned PDF" });
  await expect(assigned).toBeVisible();
  const pdf = await assigned.getAttribute("href");
  expect((await reviewer.request.get(pdf!)).status()).toBe(200);
  expect(
    await reviewer.evaluate(() => document.documentElement.scrollWidth),
  ).toBeLessThanOrEqual(360);
  await reviewer.screenshot({
    path: info.outputPath("assignment-mobile.png"),
    fullPage: true,
  });
  await reviewer.getByText("Open review workspace").click();
  reviewer.setDefaultTimeout(25000);
  const draft = reviewer.getByRole("region", { name: "Review workspace" });
  await draft.getByLabel("Find a passage").fill("ruled table");
  await draft.getByRole("button", { name: "Search evidence" }).click();
  const result = draft
    .locator(".review-citation")
    .filter({ hasText: "ruled table" })
    .first();
  await result.getByText("Highlight on page 1").click();
  await expect(result.locator("mark")).toContainText("ruled table");
  const source = result.getByRole("link", { name: "Open page 1" });
  await expect(source).toHaveAttribute("href", pdf + "#page=1");
  // Headless Chromium may download the PDF instead of exposing a viewer tab.
  await source.click();
  const pageResponse = await reviewer.request.get(
    (await source.getAttribute("href")) as string,
  );
  expect(pageResponse.status()).toBe(200);
  expect(pageResponse.headers()["content-type"]).toContain("application/pdf");
  await result.getByText("Add observation about this passage").click();
  await draft
    .getByLabel("Observation text")
    .fill("Please clarify the table labels.");
  await draft
    .getByLabel("Summary for authors")
    .fill("The study presents a compact example.");
  for (const name of [
    "Originality",
    "Methodology",
    "Technical quality",
    "Writing clarity",
    "Significance",
    "Experimental evaluation",
    "Reproducibility",
  ]) {
    await draft.getByRole("combobox", { name, exact: true }).selectOption("4");
  }
  await draft
    .getByLabel("Recommendation for editor")
    .selectOption("minor_revision");
  await expect(
    draft.getByRole("button", { name: "Submit review" }),
  ).toBeDisabled();
  await draft.getByRole("button", { name: "Save draft" }).click();
  await expect(draft.getByText("Draft saved.")).toBeVisible();
  expect(
    await reviewer.evaluate(() => document.documentElement.scrollWidth),
  ).toBeLessThanOrEqual(360);
  await reviewer.screenshot({
    path: info.outputPath("review-draft-mobile.png"),
    fullPage: true,
  });
  await reviewer.reload();
  await reviewer.setViewportSize({ width: 1440, height: 980 });
  await reviewer.getByText("Open review workspace").click();
  await expect(draft.getByLabel("Observation text")).toHaveValue(
    "Please clarify the table labels.",
  );
  await expect(draft.getByText("Open page 1")).toBeVisible();
  await draft.screenshot({ path: info.outputPath("review-draft.png") });
  await draft.getByLabel("I checked the evidence", { exact: false }).check();
  await draft.getByRole("button", { name: "Submit review" }).click();
  await expect(assigned).toHaveCount(0);
  await checks.getByText("Refresh checks").click();
  await checks.getByText("View submitted review").click();
  await expect(
    checks.getByText("Please clarify the table labels."),
  ).toBeVisible();
  if (revise) {
    await desk.getByText("Review differences").click();
    await expect(desk.getByText(/1 valid review submitted/)).toBeVisible();
    await desk.getByText("Editorial decision").click();
    await desk
      .getByLabel("Message to the author")
      .fill("Please expand the table notes.");
    await desk.getByLabel(/Clarify the table labels/i).check();
    await desk.getByText("Record private decision").click();
    await expect(
      desk.getByText("Please expand the table notes."),
    ).toBeVisible();
    await desk.screenshot({ path: info.outputPath("private-decision.png") });
    await page.reload();
    await expect(page.getByText("Extracted", { exact: true })).toBeVisible();
    await expect(page.getByText("Please expand the table notes.")).toHaveCount(
      0,
    );
    await desk.getByLabel("I checked the wording", { exact: false }).check();
    await desk.getByText("Release to author").click();
    await expect(
      editor.getByText("Revision requested", { exact: true }),
    ).toBeVisible();
    await page.reload();
    await expect(
      page.getByText("Please expand the table notes."),
    ).toBeVisible();
    const decisionFile = page.waitForEvent("download");
    await page.getByText("Download decision").click();
    const released = readFileSync(await (await decisionFile).path(), "utf-8");
    expect(released).toContain("Please clarify the table labels.");
    expect(released).toContain("Please expand the table notes.");
    await page
      .locator("section")
      .filter({ has: page.getByRole("heading", { name: "Released decision" }) })
      .last()
      .screenshot({ path: info.outputPath("author-decision.png") });
    await page
      .getByLabel("Response to the editor")
      .fill("We added a second page with more information.");
    await page
      .getByLabel(/Reply to comment 1/)
      .fill("We clarified the labels below the table.");
    await page.getByText("Create revised draft").click();
    await page.getByLabel("Choose PDF").setInputFiles({
      name: "revision.pdf",
      mimeType: "application/pdf",
      buffer: Buffer.from(actors.revision, "base64"),
    });
    await page.getByRole("button", { name: "Upload PDF" }).click();
    await expect(page.getByText("PDF validated", { exact: false })).toBeVisible(
      { timeout: 75000 },
    );
    await page.getByRole("button", { name: "Submit manuscript" }).click();
    await page.getByText("Confirm submission").click();
    await expect(
      page.getByText("Your submission is locked", { exact: false }),
    ).toBeVisible();
    await editor.reload();
    await editor.getByLabel("Review mode").selectOption("double_blind");
    await editor.getByText("Start screening").click();
    await editor.getByRole("checkbox").check();
    await editor.getByRole("button", { name: "Extract text" }).click();
    await desk.getByText("Compare versions").click({ timeout: 75000 });
    await expect(desk.getByText("Reviewer concerns · 1")).toBeVisible();
    await desk.getByText("View text differences").click();
    await desk.getByText("Record assessment").click();
    await desk
      .getByLabel("Editor assessment")
      .selectOption("Partially Addressed");
    await desk
      .getByLabel("Reason for this assessment")
      .fill("New page checked. Labels still need detail.");
    await desk.getByText("Save assessment").click();
    await expect(desk.getByText("Editor · Partially Addressed")).toBeVisible();
    await desk.screenshot({ path: info.outputPath("version-comparison.png") });
    await editor.getByText("Prepare anonymous copy").click();
    await editor
      .getByLabel("Reviewer text")
      .fill("Methods. Independent examples were collected and evaluated.");
    await editor
      .getByLabel("Anonymous invitation summary")
      .fill("A controlled example of table layout.");
    await editor.getByText("Generate preview").click();
    await expect(editor.getByText("Inspect anonymous PDF")).toBeVisible();
    await editor
      .locator("section")
      .filter({
        has: editor.getByRole("heading", {
          name: "Double-blind reviewer copy",
        }),
      })
      .last()
      .screenshot({ path: info.outputPath("anonymous-copy.png") });
    await editor.getByLabel("I verified the PDF", { exact: false }).check();
    await editor.getByText("Approve reviewer copy").click();
    await expect(editor.getByText(/Approved for this version/)).toBeVisible();
    expect(keyWarnings).toEqual([]);
    await reviewer.close();
    await editorSession.close();
    return;
  }
  await reviewer.getByText("View submitted review").click();
  await reviewer.getByText("Declare a conflict").click();
  await reviewer
    .getByLabel("Conflict details")
    .fill("Prior research collaboration");
  await reviewer.getByText("Report conflict and invalidate review").click();
  await expect(
    reviewer.getByText("Prior research collaboration"),
  ).toBeVisible();
  await expect(assigned).toHaveCount(0);
  expect((await reviewer.request.get(pdf!)).status()).toBe(404);
  await checks.getByText("Refresh checks").click();
  await expect(checks.getByText("Prior research collaboration")).toBeVisible();
  await page.reload();
  await page.getByText("Suggest a correction").click();
  await page.getByLabel("Replacement").fill("Corrected test title");
  await page.getByLabel("Reason").fill("Verified against the fixture");
  await page.getByRole("button", { name: "Send suggestion" }).click();
  await expect(
    page.getByText("Author suggested", { exact: false }),
  ).toBeVisible();
  await editor.reload();
  await editor.getByText("Approve suggestion").click();
  await expect(
    editor.getByText("Editor applied", { exact: false }),
  ).toBeVisible();
  await expect(
    editor.getByRole("button", { name: "Build search index" }),
  ).toBeVisible();
  await expect(checks.getByText("Prior research collaboration")).toBeVisible();
  await comparison.getByText("Synthetic comparison text · p. 4").click();
  await comparison.getByText("Revoke source permission").click();
  await expect(
    comparison.getByText("Comparison unavailable", { exact: false }),
  ).toBeVisible();
  await page.reload();
  await page.getByRole("button", { name: "Withdraw manuscript" }).click();
  await page.getByText("Confirm withdrawal").click();
  await expect(page.locator(".stage")).toHaveText("Withdrawn");
  await editor.reload();
  await expect(editor.getByRole("main").getByRole("alert")).toContainText(
    "Manuscript not found",
  );
  await editor.getByRole("link", { name: "Reviewer directory" }).click();
  await expect(
    editor.getByText("Multilingual document retrieval").first(),
  ).toBeVisible();
  await reviewer.close();
  expect(keyWarnings).toEqual([]);
  await editorSession.close();
}
