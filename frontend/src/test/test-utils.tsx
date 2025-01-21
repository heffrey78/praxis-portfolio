import { render as rtlRender } from '@testing-library/react';
import { BrowserRouter } from 'react-router-dom';
import userEvent from '@testing-library/user-event';
import { expect, afterEach } from 'vitest';
import { cleanup } from '@testing-library/react';
import * as matchers from '@testing-library/jest-dom/matchers';
import { Suspense } from 'react';

// Extend Vitest's expect method with methods from react-testing-library
expect.extend(matchers);

// Clean up after each test
afterEach(() => {
  cleanup();
});

function render(ui: React.ReactElement, { route = '/' } = {}) {
  window.history.pushState({}, 'Test page', route);

  return {
    user: userEvent.setup(),
    ...rtlRender(ui, {
      wrapper: ({ children }) => (
        <BrowserRouter>
          <Suspense fallback={<div role="status">Loading...</div>}>
            {children}
          </Suspense>
        </BrowserRouter>
      ),
    }),
  };
}

export * from '@testing-library/react';
export { render }; 