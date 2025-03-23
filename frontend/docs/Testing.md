### Test Structure

#### Test Isolation
- Each test should be completely independent and not rely on the state of other tests
- This isolation makes tests easier to debug and maintain
- Use fixtures and setup/teardown to ensure clean test environments

#### Test Organization 
- Tests should be organized in separate files from the main application code
- Follow naming convention `test_*.py` for test files
- Group related tests into test classes or modules
- Use descriptive test names that indicate what is being tested

#### Test Comments and Structure
- Each test should follow the "Arrange-Act-Assert" (AAA) pattern
- Use comments to clearly separate these sections:
  ```typescript
    /**
    * Example test in TypeScript using AAA and Given/When/Then comments
    *
    * References:
    * - AAA (Arrange, Act, Assert) testing pattern: 
    *   https://xp123.com/articles/3a-arrange-act-assert
    * - Jest documentation:
    *   https://jestjs.io/docs/getting-started
    * - Given/When/Then (BDD-style) user stories:
    *   https://cucumber.io/docs/gherkin/
    */

    import { describe, it, expect } from '@jest/globals';

    // A simple function to be tested.
    function add(a: number, b: number): number {
    return a + b;
    }

    describe('add() function', () => {
    it('should correctly add two positive numbers', () => {
        // --- AAA: Arrange, Act, Assert ---

        // Given: two positive numbers (2 and 3)
        const a = 2;
        const b = 3;

        // When: we call the add function
        const result = add(a, b);

        // Then: the result should be 5
        expect(result).toBe(5);
    });
    });
  ```
- Comments help make tests self-documenting and easier to maintain
- The Given/When/Then format helps think through test cases from a user's perspective
- Keep the sections clearly separated to make tests easier to read and debug

### Essential Test Types

#### Unit Tests
Write focused tests for individual components and functions that:
- Verify specific functionality in isolation
- Test one concept per test function
- Use clear, descriptive test names
- Mock external dependencies
- Focus on testing business logic

#### Integration Tests
Create tests that validate:
- Interactions between components
- External service integrations 
- Complete request-response cycles
- Database operations
- API endpoint behaviors

General principles for all tests:
    - Focus on user behavior and accessibility
    - Use semantic queries (getByRole) instead of text/class selectors
    - Test keyboard interactions
    - Avoid testing implementation details
    - Make tests resilient to UI changes
    - Include error states and edge cases
    - Test focus management and screen reader support

Best Practices:
1. ALWAYS make the minimum changes possible when refactoring, then re-test
2. Use descriptive test names that explain the scenario and expected outcome
3. Follow the AAA pattern consistently across all tests
4. Include comments that explain complex test setups or assertions
5. Test both success and failure scenarios
6. Keep tests focused and avoid testing multiple behaviors in one test
7. Use meaningful test data that represents real-world scenarios

### Mock Service Worker (MSW) with Playwright Integration

#### Setup Requirements

1. **Install Dependencies**
```bash
npm install -D msw @playwright/test
```

2. **Initialize MSW**
```bash
npx msw init public/
```
This creates the required service worker file in your public directory.

3. **Directory Structure**
```
src/
  mocks/
    handlers.ts    # Shared request handlers
    browser.ts    # Browser-specific MSW setup
e2e/
  specs/          # Playwright test files
```

#### MSW Configuration

1. **Handler Setup** (`src/mocks/handlers.ts`):
```typescript
import { http, HttpResponse } from 'msw'

// Handle both test and browser environments for API URL
const API_URL = typeof process !== 'undefined' 
  ? process.env.VITE_API_URL || 'http://localhost:8080'
  : import.meta.env.VITE_API_URL || 'http://localhost:8080'

export const handlers = [
  // Define handlers with proper headers and content types
  http.get(`${API_URL}/api/path/:param`, () => {
    return new HttpResponse(JSON.stringify({
      data: "response"
    }), {
      headers: {
        'Content-Type': 'application/json',
        'Access-Control-Allow-Origin': '*'
      }
    })
  }),
  
  // Always include CORS preflight handler
  http.options('*', () => {
    return new HttpResponse(null, {
      headers: {
        'Access-Control-Allow-Origin': '*',
        'Access-Control-Allow-Methods': 'GET, POST, OPTIONS',
        'Access-Control-Allow-Headers': '*'
      }
    })
  })
]
```

2. **Browser Setup** (`src/mocks/browser.ts`):
```typescript
import { setupWorker } from 'msw/browser'
import { handlers } from './handlers'

export const worker = setupWorker(...handlers)
```

3. **Main Entry Point** (`src/main.tsx`):
```typescript
async function enableMocking() {
  if (process.env.NODE_ENV === 'development') {
    const { worker } = await import('./mocks/browser')
    return worker.start({
      onUnhandledRequest: 'warn',
    })
  }
}

enableMocking().then(() => {
  // Application initialization
})
```

#### Playwright Test Setup

1. **Test Structure**:
```typescript
import { test, expect } from '@playwright/test'
import { setupServer } from 'msw/node'
import { handlers } from '../src/mocks/handlers'

// Create MSW server
const server = setupServer(...handlers)

// Setup and teardown
test.beforeAll(async () => {
  await server.listen({
    onUnhandledRequest: 'warn'
  })
})
test.afterAll(() => server.close())
test.afterEach(() => server.resetHandlers())

test.describe('Feature Test', () => {
  test('should handle mocked responses', async ({ page }) => {
    // Navigate to page
    await page.goto('http://localhost:5173/path')
    
    // Wait for loading states
    await expect(page.getByRole('progressbar')).not.toBeVisible()
    
    // Assert on mocked response data
    await expect(
      page.getByRole('heading', { name: 'Expected Content' })
    ).toBeVisible()
  })
})
```

#### Common Pitfalls and Solutions

1. **Environment Variables**:
- Handle both test and browser environments for API URLs
- Use environment-specific variables (process.env vs import.meta.env)
- Provide fallback values for local development

2. **Response Headers**:
- Always include proper Content-Type headers
- Set CORS headers for all responses
- Include OPTIONS handler for CORS preflight requests

3. **Request Handling**:
- Use path parameters (`:param`) for dynamic routes
- Return properly structured response bodies
- Match response types to what your application expects

4. **Test Assertions**:
- Wait for loading states to complete
- Use semantic queries (getByRole) over text/class selectors
- Include timeouts for async operations
- Test both success and error states

5. **Debug Logging**:
```typescript
// Add these in tests when debugging
page.on('console', msg => console.log('Browser console:', msg.type(), msg.text()))
page.on('request', req => console.log('Request:', req.method(), req.url()))
page.on('response', res => console.log('Response:', res.status(), res.url()))
```

#### Best Practices

1. **Handler Organization**:
- Share handlers between tests and development
- Group related endpoints together
- Use TypeScript for better type safety
- Document expected request/response shapes

2. **Test Structure**:
- Follow AAA pattern (Arrange, Act, Assert)
- Test one scenario per test case
- Include both happy and error paths
- Use meaningful test data

3. **Performance**:
- Reset handlers between tests
- Clean up server after all tests
- Avoid unnecessary API calls
- Use appropriate timeouts

4. **Maintenance**:
- Keep mock data up to date with API changes
- Document mock behavior and assumptions
- Use constants for shared values
- Include error scenarios

Remember: MSW is not just a testing tool - it's also valuable for development and debugging. Using shared handlers ensures consistency across your testing and development environments.

