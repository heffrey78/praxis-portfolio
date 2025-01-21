Below is a summary of how to configure MSW and Playwright so that network mocking only runs when you actually want it (e.g., in a test or CI environment), and does not interfere with every request in local development or production. This setup is considered a common best practice when using MSW, especially alongside Playwright.

---

## 1. Distinguish Between Environments

A typical best practice is:

- **Production**: No MSW. All network requests go to real services.  
- **Local Development**:  
  - Option A: Use real services if you prefer.  
  - Option B: Start MSW in the browser for local development if you want your dev environment fully mocked.  
- **Unit/Integration Tests (Vitest/Jest)**: Use MSW in "node" mode to mock HTTP calls so tests do not rely on external APIs.  
- **E2E Tests (Playwright)**: Usually also run MSW in "node" mode to intercept network requests before they ever reach the browser. That way, you don't have to start the browser-based MSW worker.

Below are concrete steps to achieve that separation.

---

## 2. Use MSW in **Node Mode** for Playwright E2E Tests

In your **Playwright** tests, you already have a setup somewhat like:

```ts
// e2e/overview.spec.ts
import { test, expect } from '@playwright/test';
import { setupServer } from 'msw/node';
import { handlers } from '../src/mocks/handlers';

const server = setupServer(...handlers);

test.beforeAll(() => {
  server.listen({ onUnhandledRequest: 'warn' });
});
test.afterAll(() => {
  server.close();
});
test.afterEach(() => {
  server.resetHandlers();
});

// your tests...
```

This is the recommended approach for e2e because:
1. **No extra code in your Vite dev server**. Playwright hits your local server, but requests are intercepted on the Node side.  
2. You avoid the overhead (and warnings) of a browser-based Service Worker.  
3. You have a single source of truth (`handlers.ts`) for your request mocking.

**Tip**: Do not import `browser.ts` or call `worker.start()` in the Playwright environment. Instead, rely on `msw/node`.

---

## 3. Only Start the **Browser Worker** Conditionally

In your `src/main.tsx` (or anywhere you currently run `worker.start()`), wrap it in a guard:

```ts
// src/main.tsx
async function enableMocking() {
  // For example, only enable MSW browser worker if 
  // VITE_ENABLE_MSW is "true" *OR* if import.meta.env.MODE === 'development'
  if (import.meta.env.MODE === 'development') {
    const { worker } = await import('./mocks/browser');
    return worker.start({
      onUnhandledRequest: 'warn',
    });
  }
}

enableMocking().then(() => {
  // Your standard React DOM createRoot call
});
```

### Example Variation Using an Env Flag

If you prefer a dedicated environment variable (like `VITE_ENABLE_MSW`) so that you can run dev mode with _or_ without MSW easily:

```ini
# .env.development
VITE_ENABLE_MSW=true
```

```ts
// src/main.tsx
async function enableMocking() {
  if (import.meta.env.VITE_ENABLE_MSW === 'true') {
    const { worker } = await import('./mocks/browser');
    return worker.start({ onUnhandledRequest: 'warn' });
  }
}
```

Then you can switch it on or off just by toggling that variable or using multiple .env files.

---

## 4. Don't Double-Up Browser Worker + Node Server in Tests

Because your Playwright tests are already creating a Node-based MSW server (`setupServer(...)`), you don't need to also run `worker.start()` in the browser during E2E. In fact, that double registration is the main reason you see warnings that MSW is intercepting everything—**the dev server plus the Service Worker plus the Node server** are all interfering at once.

**Solution**: Use Node-based MSW in your e2e test environment (Playwright), and use the browser-based MSW worker _only_ if you explicitly want to see mocks in local dev manually.

---

## 5. Suppressing or Allowing Unhandled Requests

By default, MSW warns for every unhandled request. You can change this behavior either globally:

```ts
server.listen({ onUnhandledRequest: 'bypass' }); 
```

...or with other settings: `error`, `warn`, `bypass`.

- **`error`**: Throw an error immediately upon any request that doesn't match a handler.  
- **`warn`**: (Default) Logs a warning but continues.  
- **`bypass`**: Lets unhandled requests pass through to the actual network (like an open pass-through) with no warnings.

If you want to keep your dev environment or e2e environment partially mocked (for certain endpoints) but still allow other endpoints to go to the real network, set `onUnhandledRequest: 'bypass'`.

---

## 6. Example Folder and File Setup

A typical folder layout for MSW usage might be:

```
src/
  mocks/
    handlers.ts      # Shared request handlers
    browser.ts       # setupWorker(...handlers)
    server.ts        # setupServer(...handlers)
  main.tsx
  ...
e2e/
  some-test.spec.ts  # Node-based MSW inside Playwright
```

**Playwright** uses `server.ts` inside each test:
```ts
import { setupServer } from 'msw/node';
import { handlers } from '../../src/mocks/handlers';

const server = setupServer(...handlers);
```

**Local dev** uses `browser.ts` only if an env var says so:
```ts
// src/mocks/browser.ts
import { setupWorker } from 'msw/browser';
import { handlers } from './handlers';

export const worker = setupWorker(...handlers);
```

**Unit tests** use `msw/node` directly in a Vitest/Jest setup:
```ts
// src/test/setup.ts
import { beforeAll, afterEach, afterAll } from 'vitest';
import { setupServer } from 'msw/node';
import { handlers } from '../mocks/handlers';

const server = setupServer(...handlers);

beforeAll(() => server.listen({ onUnhandledRequest: 'warn' }));
afterAll(() => server.close());
afterEach(() => server.resetHandlers());
```

---

## 7. Summary of the Refactor

1. **Remove** the unconditional `worker.start()` from your normal Vite dev code. Wrap it behind an environment check:
   ```js
   if (import.meta.env.MODE === 'development') {
     worker.start();
   }
   ```

2. **Use** the Node-based MSW `setupServer(...)` in your **Playwright** E2E tests, not the browser worker. This ensures that only your tests are mocked, and the dev server remains either real or conditionally mocked for local dev.

3. **Optionally** define a `VITE_ENABLE_MSW` variable for local dev so that you can turn mocks on or off quickly.

4. For any requests you don't specifically handle in `handlers.ts`, decide whether you want them to pass through or error out. E.g. `server.listen({ onUnhandledRequest: 'bypass' })`.

This approach ensures:

- Your CI/production environment never sees MSW warnings or tries to load the service worker.  
- Your local dev environment can use the real network or the MSW worker—whatever you decide.  
- Your tests are fully controlled by MSW's Node server, so they never require the real network or a spinning dev server.  
- The unhandled request warnings from MSW are gone (or only appear in the environment you actually want them).  

---

### References & Further Reading

- **MSW Official Docs**:  
  - ["Mocking in Node" (msw/node)](https://mswjs.io/docs/getting-started/integrate/node)  
  - ["Mocking in the Browser" (msw/browser)](https://mswjs.io/docs/getting-started/integrate/browser)  
  - ["Configuration: onUnhandledRequest"](https://mswjs.io/docs/api/setup-server#onunhandledrequest)

- **Playwright Docs**:  
  - ["Intercept network" examples for Node-based mocking](https://playwright.dev/docs/network).  

Following this layout keeps each environment (dev, test, prod) well-separated, with no confusion about which environment is intercepting your requests.

## Progress Update

### Completed Changes:
1. Updated `main.tsx` to use `VITE_ENABLE_MSW` environment variable instead of `NODE_ENV` for more explicit control
2. Created a shared `handlers.ts` file with proper API URL handling for both browser and node environments
3. Created browser-specific setup in `browser.ts` using `setupWorker`
4. Created server-specific setup in `server.ts` using `setupServer` for tests
5. Updated Playwright test to use shared server setup and bypass unhandled requests
6. Created `.env.development` with MSW configuration
7. Updated all Playwright test files to use shared server setup
8. Created Vitest setup file with MSW configuration
9. Added comprehensive MSW documentation for developers
10. Fixed module resolution with new tsconfig.test.json
11. Added enhanced debug logging utilities
12. Created environment-specific handlers for development and test
13. Added MSW verification tests

### Additional Improvements:
1. Created unified API URL configuration in `config.ts` to ensure consistent API URLs across environments
2. Added safeguards to prevent browser worker initialization in test environment
3. Enhanced worker.start() guard in main.tsx to be more explicit about development mode
4. Added error handling for MSW initialization

These changes ensure:
- API URLs are consistent across all environments
- No accidental double-mocking in test environment
- Clearer control over when MSW is enabled in development
- More robust error handling during initialization
