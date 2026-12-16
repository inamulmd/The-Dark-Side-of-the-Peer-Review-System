import { test, expect, type APIRequestContext } from "@playwright/test";
import { randomUUID } from "node:crypto";

async function inboxLink(
  request: APIRequestContext,
  email: string,
  action: string,
) {
  const api = "http://127.0.0.1:18026/api/v1/";
  let link = "";
  await expect
    .poll(async () => {
      const response = await (await request.get(api + "messages")).json();
      for (const m of response.messages) {
        if (m.To[0].Address !== email) continue;
        const full = await (await request.get(api + "message/" + m.ID)).json();
        link =
          full.Text.split(/\s+/).find((s: string) =>
            s.startsWith("http://127.0.0.1:3100/" + action + "#"),
          ) ?? "";
        if (link) break;
      }
      return Boolean(link);
    })
    .toBeTruthy();
  return link;
}

test("verified author can save a profile, sign out and reset their password", async ({
  page,
  request,
}, info) => {
  const email = "demo-" + randomUUID() + "@example.org";
  const password = randomUUID();
  await page.goto("/");
  await expect(page.getByText("Local workspace")).toBeVisible();
  await page.evaluate(() => document.fonts.ready);
  await page.screenshot({ path: info.outputPath("desktop.png") });
  await page.getByRole("link", { name: "Create an account" }).click();
  await page.getByLabel("Full name").fill("Avery Researcher");
  await page.getByLabel("Email address").fill(email);
  await page.getByLabel("Password", { exact: true }).fill(password);
  await page.getByRole("button", { name: "Create account" }).click();
  await expect(page.getByText("Check your inbox")).toBeVisible();
  await page.goto(await inboxLink(request, email, "verify"));
  await page.getByRole("button", { name: "Verify email" }).click();
  await page.getByText("Return to sign in").click();
  const login = async (pw: string) => {
    await page.getByLabel("Email address").fill(email);
    await page.getByLabel("Password", { exact: true }).fill(pw);
    await page.getByRole("button", { name: "Sign in" }).click();
    await expect(page.getByText("Welcome, Avery")).toBeVisible();
  };
  await login(password);
  await expect(page.getByText("No notifications yet")).toBeVisible();
  await page.getByText("Edit profile").click();
  await page.getByLabel("Machine Learning", { exact: true }).check();
  await page.getByRole("button", { name: "Add affiliation" }).click();
  await page
    .getByLabel("Institution", { exact: true })
    .fill("Synthetic Research Institute");
  await page.getByLabel("Start date").fill("2024-03-15");
  await page.getByText("Save profile").click();
  await expect(page.getByText("Welcome, Avery")).toBeVisible();
  await page.reload();
  await expect(page.getByText("Synthetic Research Institute")).toBeVisible();
  await expect(page.getByText("Machine Learning")).toBeVisible();
  await page.screenshot({ path: info.outputPath("account.png") });
  await page.getByText("Sign out").click();
  await expect(page.getByText("Welcome back")).toBeVisible();
  await page.goto("/dashboard");
  await expect(page.getByText("Welcome back")).toBeVisible();
  await page.getByText("Forgot password?").click();
  await expect(page.getByRole("heading", { name: "Reset your password" })).toBeVisible();
  await expect(page.getByText("Local workspace")).toBeVisible();
  await expect(page.locator("form")).toHaveAttribute("method", "post");
  await page.getByLabel("Email address").fill(email);
  const resetRequested = page.waitForResponse("**/api/v1/auth/forgot");
  await page.getByRole("button", { name: "Send reset link" }).click();
  expect((await resetRequested).status()).toBe(202);
  await expect(page.getByText("Check your inbox")).toBeVisible();
  expect(new URL(page.url()).search).toBe("");
  await page.goto(await inboxLink(request, email, "reset"));
  await page.getByLabel("New password", { exact: true }).fill(password + "2");
  await page.getByText("Update password").click();
  await page.getByText("Return to sign in").click();
  await login(password + "2");
  await expect(page.getByText("Password changed")).toBeVisible();
  await page.getByText("Mark read", { exact: true }).click();
  await expect(page.getByText("Mark unread", { exact: true })).toBeVisible();
});

test("narrow viewport keeps account fields and buttons accessible", async ({
  page,
}, info) => {
  await page.setViewportSize({ width: 360, height: 760 });
  await page.goto("/register");
  await expect(page.getByText("Local workspace")).toBeVisible();
  expect(
    await page.evaluate(() => document.documentElement.scrollWidth),
  ).toBeLessThanOrEqual(360);
  await page.screenshot({
    path: info.outputPath("mobile.png"),
    fullPage: true,
  });
});
