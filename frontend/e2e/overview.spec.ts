import { test, expect } from '@playwright/test'

test.describe('Overview Page', () => {
  test.beforeEach(async ({ page }) => {
    // Log all console messages
    page.on('console', msg => {
      console.log(`Browser Console [${msg.type()}]:`, msg.text())
    })
  })

  test('displays overview content correctly', async ({ page }) => {
    console.log('=== Starting Overview Page Test ===')
    
    // Go to the overview page
    await page.goto('/result/test-video-id/overview')
    console.log('=== Page Navigation Complete ===')
    
    // Wait for loading state to finish
    await expect(page.getByRole('progressbar')).not.toBeVisible({ timeout: 10000 })
    console.log('=== Loading State Complete ===')
    
    // Wait for content to load
    await expect(
      page.getByText('A comprehensive introduction to artificial intelligence and machine learning concepts.')
    ).toBeVisible({ timeout: 10000 })
    console.log('=== Content Loaded ===')

    // Verify key points
    await expect(page.getByRole('heading', { name: 'Key Points' })).toBeVisible()
    const keyPoints = [
      "Definition of AI and ML",
      "Types of machine learning",
      "Common applications"
    ]
    for (const point of keyPoints) {
      await expect(page.getByText(point)).toBeVisible()
    }

    // Verify key questions
    await expect(page.getByRole('heading', { name: 'Key Questions' })).toBeVisible()
    const keyQuestions = [
      "What is artificial intelligence?",
      "How does machine learning work?",
      "What are the main applications of AI?"
    ]
    for (const question of keyQuestions) {
      await expect(page.getByText(question)).toBeVisible()
    }
  })
})