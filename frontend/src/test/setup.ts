import '@testing-library/jest-dom';
import { afterAll, afterEach, beforeAll } from 'vitest';
import { server } from '@/mocks/server';

// Ensure we're in test environment
process.env.NODE_ENV = 'test';

beforeAll(() => {
  // Start MSW server with bypass for unhandled requests
  server.listen({ onUnhandledRequest: 'bypass' });
});

afterAll(() => {
  // Clean up after all tests are done
  server.close();
});

afterEach(() => {
  // Reset handlers between tests
  server.resetHandlers();
}); 