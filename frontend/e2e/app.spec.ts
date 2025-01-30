import { test, expect } from '@playwright/test';

test('should load the homepage', async ({ page }) => {
  await page.goto('/');
  
  await page.content();
  
  // Check page title
  await expect(page).toHaveTitle(/AudioVideo Compression Toolkit/);
  
  // Check main heading using semantic role selector
  const mainHeading = page.getByRole('heading', { name: 'AudioVideo Compression Toolkit', level: 1 }).first();
  await expect(mainHeading).toBeVisible();
  
  // Verify URL input exists
  await expect(page.getByRole('textbox', { name: /Enter YouTube or webpage URL/i })).toBeVisible();
});
