import { test, expect } from '@playwright/test'

test.describe('Quiz Functionality', () => {
  test.beforeEach(async ({ page }) => {
    // Log all console messages
    page.on('console', msg => {
      console.log(`Browser Console [${msg.type()}]:`, msg.text())
    })
  })

  test('should handle basic quiz flow', async ({ page }) => {
    console.log('=== Starting Quiz Test ===')
    
    await page.goto('/result/test-video-id/quiz')
    console.log('=== Page Navigation Complete ===')

    // Wait for and verify the chapter title
    await expect(page.getByText('Test Chapter')).toBeVisible()
    
    // Click the chapter to start
    await page.getByRole('cell', { name: 'Test Chapter' }).click()
    
    // Question 1
    await expect(page.getByText('What is 1 + 1?')).toBeVisible()
    await page.getByText('2').click()
    await expect(page.getByText('🎉 Correct!')).toBeVisible()
    await page.getByRole('button', { name: 'Next Question' }).click()
    
    // Question 2
    await expect(page.getByText('What color is the sky?')).toBeVisible()
    await page.getByText('Blue').click()
    await expect(page.getByText('🎉 Correct!')).toBeVisible()
    await page.getByRole('button', { name: 'Next Question' }).click()
    
    // Question 3
    await expect(page.getByText('Which planet is closest to the sun?')).toBeVisible()
    
    // Test incorrect answer first
    await page.getByText('Venus').click()
    await expect(page.getByText('❌ Incorrect')).toBeVisible()
    
    // Then correct answer
    await page.getByText('Mercury').click()
    await expect(page.getByText('🎉 Correct!')).toBeVisible()
    
    // Verify final score (2 out of 3 on first try)
    await expect(page.getByText('Score: 67%')).toBeVisible()
  })
}) 