import { describe, it, expect } from 'vitest';
import { render, screen, waitFor } from './test/test-utils';
import userEvent from '@testing-library/user-event';
import { createMemoryRouter, RouterProvider } from 'react-router-dom';
import { router } from './routes';
import { Suspense } from 'react';

describe('Application Routes', () => {
  const renderWithRouter = (initialEntry = '/') => {
    const testRouter = createMemoryRouter(router.routes, {
      initialEntries: [initialEntry],
    });
    
    const utils = render(
      <Suspense fallback={<div>Loading...</div>}>
        <RouterProvider router={testRouter} />
      </Suspense>
    );

    return {
      ...utils,
      user: userEvent.setup(),
      router: testRouter
    };
  };

  describe('Navigation', () => {
    it('allows users to navigate between pages', async () => {
      // Given: A user starts on the home page
      const { user } = renderWithRouter('/');
      
      // When: They click the history link in the navigation
      const historyLink = screen.getByRole('link', { name: /go to history page/i });
      await user.click(historyLink);
      
      // Then: The URL should change to /history
      await waitFor(() => {
        expect(window.location.pathname).toBe('/history');
      });

      // When: They click to go back home
      const homeLink = screen.getByRole('link', { name: /go to home page/i });
      await user.click(homeLink);
      
      // Then: The URL should change back to home
      await waitFor(() => {
        expect(window.location.pathname).toBe('/');
      });
    });

    it('supports keyboard navigation', async () => {
      // Given: A user starts on the home page
      const { user } = renderWithRouter('/');

      // When: They use the tab key to navigate
      await user.tab();
      
      // Then: They should be able to focus navigation elements
      const firstLink = screen.getByRole('link', { name: /go to home page/i });
      expect(document.activeElement).toBe(firstLink);
      
      await user.tab();
      const secondLink = screen.getByRole('link', { name: /go to history page/i });
      expect(document.activeElement).toBe(secondLink);
    });
  });

  describe('Error Handling', () => {
    it('shows error page for invalid routes', async () => {
      // Given: A user visits an invalid URL
      renderWithRouter('/invalid-path');

      // Then: They should see an error message
      await waitFor(() => {
        expect(screen.getByRole('heading', { name: /not found/i })).toBeInTheDocument();
      });

      // And: They should have a way to return to the home page
      expect(screen.getByRole('link', { name: /back to home/i })).toBeInTheDocument();
    });

    it('allows returning to home from error page', async () => {
      // Given: A user is on an error page
      const { user } = renderWithRouter('/invalid-path');

      // When: They click to return home
      const homeLink = screen.getByRole('link', { name: /back to home/i });
      await user.click(homeLink);

      // Then: They should be taken back to the home page
      await waitFor(() => {
        expect(window.location.pathname).toBe('/');
      });
    });
  });
}); 