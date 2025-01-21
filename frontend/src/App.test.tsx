import { screen } from '@testing-library/react';
import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest';
import App from './App';
import { render } from './test/test-utils';

describe('App', () => {
  describe('Navigation', () => {
    it('provides accessible navigation structure', () => {
      // Given: The app is rendered
      render(<App />);

      // When: The user accesses the page
      // Then: All required landmark regions are present
      expect(screen.getByRole('banner')).toBeInTheDocument();
      expect(screen.getByRole('navigation')).toBeInTheDocument();
      expect(screen.getByRole('main')).toBeInTheDocument();
    });

    it('allows keyboard navigation through main menu', async () => {
      // Given: The app is rendered with focus at start
      const { user } = render(<App />);

      // When: The user tabs through the navigation
      await user.tab();
      
      // Then: Focus moves through navigation elements in correct order
      const homeLink = screen.getByRole('link', { name: /go to home page/i });
      expect(homeLink).toHaveFocus();
      
      await user.tab();
      const historyLink = screen.getByRole('link', { name: /go to history page/i });
      expect(historyLink).toHaveFocus();
    });
  });

  describe('Content Loading', () => {
    it('shows loading state while content is loading', async () => {
      // Given: A component that will suspend
      const SuspendedComponent = () => {
        throw new Promise(() => {}); // Never resolves, keeps suspense boundary active
      };

      // When: The app is rendered with a suspended component
      render(
        <App>
          <SuspendedComponent />
        </App>
      );

      // Then: Loading indicator is shown and accessible
      const loadingStatus = screen.getByRole('status');
      expect(loadingStatus).toBeInTheDocument();
      expect(screen.getByRole('progressbar', { name: /loading page content/i })).toBeInTheDocument();
    });

    it('displays main content when loaded', () => {
      // Given: The app is rendered
      render(<App />);

      // When: Content is loaded
      // Then: Main content area is accessible
      expect(screen.getByRole('main', { name: /main content/i })).toBeInTheDocument();
    });
  });

  describe('Error Handling', () => {
    beforeEach(() => {
      vi.spyOn(console, 'error').mockImplementation(() => {});
    });

    afterEach(() => {
      vi.restoreAllMocks();
    });

    it('catches and displays errors accessibly', () => {
      // Given: A component that will throw an error
      const ErrorComponent = () => {
        throw new Error('Test error');
      };

      // When: The app renders with an error component
      render(
        <App>
          <ErrorComponent />
        </App>
      );

      // Then: Error is displayed accessibly
      expect(screen.getByRole('alert')).toHaveTextContent(/something went wrong/i);
      expect(screen.getByRole('button', { name: /try again/i })).toBeInTheDocument();
    });
  });

  describe('Accessibility', () => {
    it('has proper landmark regions', () => {
      // Given: The app is rendered
      render(<App />);

      // When: Assessing page structure
      // Then: All required ARIA landmarks are present
      expect(screen.getByRole('banner')).toBeInTheDocument();
      expect(screen.getByRole('navigation')).toBeInTheDocument();
      expect(screen.getByRole('main')).toBeInTheDocument();
    });
  });
}); 