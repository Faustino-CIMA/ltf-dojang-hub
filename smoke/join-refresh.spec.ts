import { expect, test } from "@playwright/test";

test("a refresh during the join wizard keeps the link and drops the typed answers", async ({ page }) => {
  const token = process.env.SMOKE_JOIN_TOKEN;
  const code = process.env.SMOKE_JOIN_REFRESH_CODE || process.env.SMOKE_JOIN_CODE;
  const email = process.env.SMOKE_JOIN_REFRESH_EMAIL || process.env.SMOKE_JOIN_EMAIL;
  test.skip(!token || !code || !email, "Seed the smoke club before this run.");

  page.on("dialog", (dialog) => {
    void dialog.accept();
  });
  await page.route("**/onboarding/public/**/code/", async (route) => {
    if (route.request().method() === "POST" && !route.request().url().includes("/code/check")) {
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({ detail: "code_sent" }),
      });
      return;
    }
    await route.continue();
  });

  await page.goto(`/en/join/${token}`);
  await page.getByLabel("Email").fill(email);
  await page.getByRole("button", { name: "Send code" }).click();
  await page.getByLabel("Code").fill(code);
  await page.getByRole("button", { name: "Confirm code" }).click();
  await page.getByRole("button", { name: "Myself, 18 or over" }).click();
  await page.getByRole("button", { name: "English", exact: true }).click();
  await page.getByLabel("Last name", { exact: true }).fill("Keller");
  await page.reload();
  await expect(page.getByRole("heading", { name: "Who is joining" })).toBeVisible();
  await expect(page.getByLabel("Email")).toHaveCount(0);
  await expect(page.getByLabel("Last name", { exact: true })).toHaveCount(0);
});
