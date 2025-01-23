import { test, expect } from '@playwright/test';

test('should load the homepage', async ({ page }) => {
  await page.goto('/');
  
  await page.content()
  
  await expect(page).toHaveTitle(/AudioVideo Compression Toolkit/);
  await expect(page.getByText('AudioVideo Compression Toolkit')).toBeVisible();
});
