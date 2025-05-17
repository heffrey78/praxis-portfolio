import React from 'react';
import { render as rtlRender, cleanup } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { expect, afterEach } from 'vitest';
import * as matchers from '@testing-library/jest-dom/matchers';

expect.extend(matchers);

afterEach(() => {
  cleanup();
});

function render(ui: React.ReactElement) {
  return { user: userEvent.setup(), ...rtlRender(ui) };
}

export * from '@testing-library/react';
export { render };
