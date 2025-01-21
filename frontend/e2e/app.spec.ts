import { test, expect } from '@playwright/test';

test('should load the homepage', async ({ page }) => {
  await page.goto('/');
  await expect(page).toHaveTitle(/AudioVideo Compression Toolkit Summarizer/);
  await expect(page.getByText('AudioVideo Compression Toolkit Summarizer')).toBeVisible();
});
