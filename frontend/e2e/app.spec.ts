import { test, expect } from '@playwright/test';

test('should load the homepage', async ({ page }) => {
  await page.goto('/');
  
  await page.content();
  
  // Check page title
  await expect(page).toHaveTitle(/Praxis/);
  
  // Check main heading using semantic role selector
  const mainHeading = page.getByRole('heading', { name: 'Praxis', level: 1 }).first();
  await expect(mainHeading).toBeVisible();
  
  // Verify URL input exists
  await expect(
    page.getByRole("textbox", { name: /Enter YouTube URL/i })
  ).toBeVisible();

  // Verify the submit button exists
  await expect(page.getByRole("button", { name: /Submit URL/i })).toBeVisible();
});
