import { test, expect, type Page } from "@playwright/test";
import { execFileSync } from "node:child_process";
import { resolve } from "node:path";

test("author submits, administrator routes and editor checks a PDF", async ({
  page,
  browser,
}, info) => {
  test.setTimeout(300000);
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
  const editor = await browser.newPage();
  const keyWarnings: string[] = [];
  editor.on("console", (entry) => {
    if (entry.text().includes("two children with the same key"))
      keyWarnings.push(entry.text());
  });
  await login(editor, "editor");
  await editor.getByRole("link", { name: "Open assigned manuscripts" }).click();
  await editor.getByText("Synthetic extraction fixture").click();
  await editor.getByText("Start screening").click();
  await editor.getByRole("checkbox").check();
  await editor.getByRole("button", { name: "Extract text" }).click();
  await expect(
    editor.getByRole("heading", { name: "Extracted text" }),
  ).toBeVisible({ timeout: 75000 });
  await expect(editor.getByText("1. Methods", { exact: true })).toBeVisible();
  await editor.getByRole("button", { name: "Build search index" }).click();
  await expect(
    editor.getByText("Indexed locally", { exact: false }),
  ).toBeVisible({ timeout: 65000 });
  await editor.getByLabel("Search this version").fill("ruled table");
  await editor.getByRole("button", { name: "Search passages" }).click();
  await expect(
    editor.getByRole("link", { name: "Methodology · Page 1" }),
  ).toBeVisible();
  await editor.screenshot({
    path: info.outputPath("extraction.png"),
    fullPage: true,
  });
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
  await page.reload();
  await page.getByRole("button", { name: "Withdraw manuscript" }).click();
  await page.getByText("Confirm withdrawal").click();
  await expect(page.locator(".stage")).toHaveText("Withdrawn");
  await editor.reload();
  await expect(editor.getByRole("main").getByRole("alert")).toContainText(
    "Manuscript not found",
  );
  const reviewer = await browser.newPage();
  await login(reviewer, "reviewer");
  await reviewer.getByRole("link", { name: "My expertise" }).click();
  await reviewer
    .getByLabel("Research interests")
    .fill("Multilingual document retrieval");
  await reviewer.getByLabel("Expertise tags").fill("Search, ranking");
  await reviewer.getByRole("button", { name: "Save expertise" }).click();
  await expect(reviewer.getByText("Expertise saved")).toBeVisible();
  await reviewer
    .getByLabel("Publication title")
    .fill("Synthetic browser exercise");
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
  await editor.getByRole("link", { name: "Reviewer directory" }).click();
  await expect(
    editor.getByText("Multilingual document retrieval").first(),
  ).toBeVisible();
  await reviewer.close();
  expect(keyWarnings).toEqual([]);
  await editor.close();
});
