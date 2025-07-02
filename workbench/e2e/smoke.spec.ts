import { test, expect } from '@playwright/test';

test.describe('Smoke Tests', () => {
  test('should load the application', async ({ page }) => {
    // Navigate to the app
    await page.goto('/', { waitUntil: 'domcontentloaded' });

    // Wait for the root element to exist
    await page.locator('#root').waitFor({ state: 'attached', timeout: 10000 });

    // Give React a moment to render
    await page.waitForTimeout(1000);

    // Verify we have content
    const rootContent = await page.locator('#root').innerHTML();
    expect(rootContent).not.toBe('');
  });

  test('should have correct title', async ({ page }) => {
    await page.goto('/');
    await expect(page).toHaveTitle('Interactive Workflow Graph Builder');
  });
});
