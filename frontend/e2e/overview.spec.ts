import { test, expect } from '@playwright/test'


test.describe('Overview Page', () => {
  test.beforeEach(async ({ page }) => {
    // Optional: Add init scripts or specific setup if needed in the future.
    // For now, relying on global MSW handlers.
    // Verbose logging for debugging, can be removed once stable
    await page.addInitScript(() => {
      window.localStorage.setItem("debug", "*");
    });
    page.on("console", (msg) => {
      // console.log(`CONSOLE: ${msg.type()} - ${msg.text()}`); // Uncomment for verbose console logs
    });
    page.on("request", (request) => {
      console.log(`REQUEST: ${request.method()} ${request.url()}`); // Uncommented for verbose request logs
    });
    page.on("response", (response) => {
      console.log(`RESPONSE: ${response.status()} ${response.url()}`); // Uncommented for verbose response logs
    });
  });

  test("displays overview content correctly", async ({ page }) => {
    // Navigate to overview page for 'test-video-id'
    // Global MSW handlers should intercept API calls.
    await page.goto("/result/test-video-id/overview", {
      waitUntil: "networkidle",
    });

    // 1. Check for the main page heading (specific to Overview page, not ResultHeader)
    await expect(
      page.getByRole("heading", { name: "Overview", level: 2 })
    ).toBeVisible({ timeout: 10000 });

    // 2. Wait for any loading indicators to disappear.
    await expect(page.getByRole("progressbar")).not.toBeVisible({
      timeout: 15000,
    });

    // 3. Verify the summary text from the mock (overview.json -> summary property)
    await expect(
      page.getByText("This is a short summary extracted from the mock data.")
    ).toBeVisible();

    // 4. Verify Sections from the mock (REMOVED - sections are not part of OverviewType)
    /* 
    // Check for the title of the first section
    await expect(
      page.getByRole("heading", { name: "Mock Section 1" })
    ).toBeVisible();
    // Check for the content of the first section
    await expect(page.getByText("Content for mock section 1.")).toBeVisible();

    // Check for the title of the second section
    await expect(
      page.getByRole("heading", { name: "Mock Section 2" })
    ).toBeVisible();
    // Check for the content of the second section
    await expect(page.getByText("Content for mock section 2.")).toBeVisible();
    */

    // TODO: Add assertions for key_points and key_questions if they are rendered
    // Example:
    // await expect(page.getByText("Mock key point 1")).toBeVisible();
    // await expect(page.getByText("Mock key question 1?")).toBeVisible();

    // 5. Ensure no error messages are displayed
    await expect(page.getByText("Failed to load overview")).not.toBeVisible();
    await expect(
      page.getByText("No overview data available")
    ).not.toBeVisible();
  });
})