import '@testing-library/jest-dom';
import { afterEach } from 'vitest';
import { cleanup } from '@testing-library/react';
import '@testing-library/jest-dom/vitest';

process.env.NODE_ENV = 'test';

afterEach(() => {
  cleanup();
});
