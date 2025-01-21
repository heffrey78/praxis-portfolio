import { test, expect } from '@playwright/test'

let devServer: any

test.describe('Overview Page', () => {
  test.beforeEach(async ({ page }) => {
    // Enable verbose logging
    await page.addInitScript(() => {
      window.localStorage.setItem('debug', '*')
    })

    // Log all console messages
    page.on('console', msg => {
      console.log(`Browser Console [${msg.type()}]:`, msg.text())
    })

    // Log all requests
    page.on('request', request => {
      console.log(`Page Request: ${request.method()} ${request.url()}`)
    })

    // Log all responses
    page.on('response', response => {
      console.log(`Page Response: ${response.status()} ${response.url()}`)
    })
  })

  test('displays overview content correctly', async ({ page }) => {
    // Add a small delay to ensure server is ready
    await new Promise(resolve => setTimeout(resolve, 1000));
    
    // Navigate to overview page
    await page.goto('/result/test-video-id/overview', { waitUntil: 'networkidle' })
    
    // Wait for loading state to finish
    await expect(page.getByRole('progressbar')).not.toBeVisible()
    
    // Verify overview content with more detailed error messages
    await expect(
      page.getByRole('heading', { name: 'Overview', level: 2 })
    ).toBeVisible()

    // Verify overview content
    await expect(
      page.getByText('A comprehensive introduction to artificial intelligence and machine learning concepts.')
    ).toBeVisible()

    // Verify key points section
    await expect(page.getByRole('heading', { name: 'Key Points' })).toBeVisible()
    const keyPoints = [
      "Definition of AI and ML",
      "Types of machine learning",
      "Common applications"
    ]
    for (const point of keyPoints) {
      await expect(page.getByText(point)).toBeVisible()
    }

    // Verify key questions section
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

// Ensure cleanup after all tests
test.afterAll(async ({}, testInfo) => {
  if (testInfo.project.name === 'chromium') {
    // Only run cleanup once, from chromium project
    console.log('Cleaning up test environment...')
    
    // Close all browser contexts
    const contexts = test.info().project.context
    if (contexts) {
      await Promise.all(contexts.map(context => context.close()))
    }
    
    // Give the system a moment to release ports
    await new Promise(resolve => setTimeout(resolve, 1000))
  }
})