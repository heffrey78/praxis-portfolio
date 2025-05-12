import '@testing-library/jest-dom';
import { afterAll, afterEach, beforeAll } from 'vitest';
import { server } from '@/mocks/server';
import { vi } from "vitest";
import "@testing-library/jest-dom/vitest";

// Ensure we're in test environment
process.env.NODE_ENV = "test";

beforeAll(() => {
  // Start MSW server with bypass for unhandled requests
  server.listen({ onUnhandledRequest: "bypass" });
});

afterAll(() => {
  // Clean up after all tests are done
  server.close();
});

afterEach(() => {
  // Reset handlers between tests
  server.resetHandlers();
});

// Mock window.matchMedia
Object.defineProperty(window, 'matchMedia', {
  writable: true,
  value: vi.fn().mockImplementation((query: string) => ({
    matches: false,
    media: query,
    onchange: null,
    addListener: vi.fn(), // deprecated
    removeListener: vi.fn(), // deprecated
    addEventListener: vi.fn(),
    removeEventListener: vi.fn(),
    dispatchEvent: vi.fn(),
  })),
});

// Mock ResizeObserver
// ... existing code ... 