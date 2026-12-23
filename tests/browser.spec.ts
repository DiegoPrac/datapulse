import { expect, test } from "@playwright/test";
test("sample import, dashboard, exports and logout", async ({ page }) => {
  test.setTimeout(90000);
  const problems: string[] = [];
  page.on("pageerror", (e) => problems.push(e.message));
  page.on("console", (m) => {
    if (m.type() === "error" && !m.text().includes("401")) problems.push(m.text());
  });
  await page.goto("/");
  await page.getByText("Create account").click();
  await page.getByLabel("Email").fill(crypto.randomUUID() + "@example.test");
  await page.getByLabel("Password").fill(crypto.randomUUID());
  await page.getByText("Register", { exact: true }).click();
  await page.getByText("Try sample data").click();
  await expect(page.getByText("Monthly sales")).toBeVisible({ timeout: 40000 });
  await expect(page.getByText("5,000", { exact: true })).toBeVisible();
  for (const [width, height] of [
    [1920, 1080],
    [1366, 768],
    [768, 1024],
    [390, 844],
    [360, 800],
  ]) {
    await page.setViewportSize({ width, height });
    await expect(page.locator(".recharts-area-curve")).toBeVisible();
    await page.waitForFunction(() => document.documentElement.scrollWidth <= innerWidth);
    await page.screenshot({ path: "screenshots/" + width + ".jpg", quality: 88 });
  }
  await page.getByLabel("Search records").fill("missing-product-example");
  await expect(page.getByText("No matching transactions.")).toBeVisible();
  await page.getByText("Clear", { exact: true }).click();
  await page.getByLabel("Quality", { exact: true }).selectOption("clean");
  await expect(page.getByText("Export CSV ↓")).toHaveAttribute("href", /status=clean/);
  await page.getByText("Sign out").click();
  await expect(page.getByText("Welcome back")).toBeVisible();
  expect(problems).toEqual([]);
});
