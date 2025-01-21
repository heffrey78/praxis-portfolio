import { test, expect } from '@playwright/test'

test.describe('Quiz Functionality', () => {
  // test.beforeEach(async ({ page }) => {
  //   // Log all console messages
  //   page.on('console', msg => {
  //     console.log(`Browser Console [${msg.type()}]:`, msg.text())
  //   })
  // })

  test('should handle basic quiz flow', async ({ page }) => {
    console.log('=== Starting Quiz Test ===')
    
    await page.goto('/result/test-video-id/quiz')
    console.log('=== Page Navigation Complete ===')

    // Wait for content to load
    await expect(page.getByRole('progressbar')).not.toBeVisible()

    // Wait for and verify the chapter title
    const chapterTitle = page.getByRole('heading', { name: 'Test Chapter' })
    await expect(chapterTitle).toBeVisible({ timeout: 10000 })
  })

  test('should display first question when clicking a chapter', async ({ page }) => {
    await page.goto('/result/test-video-id/quiz')
    
    // Wait for content to load
    await expect(page.getByRole('progressbar')).not.toBeVisible()

    // Find and click the first chapter
    const firstChapter = page.getByRole('heading', { level: 2, name: 'Test Chapter' }).first()
    await expect(firstChapter).toBeVisible()
    await page.getByText('Test Chapter').click()

    // Verify question page is shown
    const backButton = page.getByRole('button', { name: 'Back to chapters' })
    await expect(backButton).toBeVisible()

    // Verify question content is shown
    const questionText = page.getByRole('heading', { level: 3 })
    await expect(questionText).toBeVisible()

    // Verify multiple choice options are shown (assuming it's a multiple choice question)
    const options = page.getByRole('button').filter({ hasText: /^[A-D]/ })
    await expect(options.first()).toBeVisible()
  })
}) 