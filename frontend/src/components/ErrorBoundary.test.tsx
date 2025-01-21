import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest';
import { render, screen, within } from '../test/test-utils';
import userEvent from '@testing-library/user-event';
import { ErrorBoundary } from './ErrorBoundary';

const ThrowError = () => {
  throw new Error('Test error');
};

describe('ErrorBoundary', () => {
  const renderComponent = (onReset = vi.fn()) => {
    const utils = render(
      <ErrorBoundary onReset={onReset}>
        <ThrowError />
      </ErrorBoundary>
    );
    return {
      ...utils,
      user: userEvent.setup(),
      onReset
    };
  };

  beforeEach(() => {
    vi.spyOn(console, 'error').mockImplementation(() => {});
  });

  afterEach(() => {
    vi.restoreAllMocks();
  });

  describe('Error Display and Accessibility', () => {
    it('provides accessible error message structure', () => {
      // Arrange
      renderComponent();
      
      // Act
      const alert = screen.getByRole('alert');
      const heading = within(alert).getByRole('heading');
      const errorMessage = screen.getByText('Test error');
      
      // Assert
      expect(alert).toHaveAttribute('aria-live', 'assertive');
      expect(heading).toHaveTextContent('Something went wrong');
      expect(errorMessage).toBeInTheDocument();
    });

    it('supports screen reader announcements', () => {
      // Arrange
      renderComponent();
      
      // Act
      const alert = screen.getByRole('alert');
      
      // Assert
      expect(alert).not.toHaveAttribute('aria-hidden');
      expect(alert).toHaveAttribute('role', 'alert');
      expect(alert).toHaveAttribute('aria-live', 'assertive');
    });
  });

  describe('Error Details Interaction', () => {
    it('allows expanding error details with keyboard', async () => {
      // Arrange
      const { user } = renderComponent();
      const detailsButton = screen.getByRole('button', { name: /show details/i });
      
      // Act
      detailsButton.focus();
      await user.keyboard('{enter}');
      
      // Assert
      const details = screen.getByRole('region', { name: /error details/i });
      expect(details).toBeVisible();
      expect(details).toHaveTextContent(/test error/i);
    });

    it('maintains focus when toggling error details', async () => {
      // Arrange
      const { user } = renderComponent();
      const detailsButton = screen.getByRole('button', { name: /show details/i });
      
      // Act
      await user.click(detailsButton);
      
      // Assert
      expect(document.activeElement).toBe(detailsButton);
    });
  });

  describe('Error Recovery', () => {
    it('provides retry functionality', async () => {
      // Arrange
      const onReset = vi.fn();
      const { user } = renderComponent(onReset);
      const retryButton = screen.getByRole('button', { name: /try again/i });
      
      // Act
      await user.click(retryButton);
      
      // Assert
      expect(onReset).toHaveBeenCalled();
    });

    it('allows dismissing error message', async () => {
      // Arrange
      const onReset = vi.fn();
      const { user } = renderComponent(onReset);
      const dismissButton = screen.getByRole('button', { name: /dismiss/i });
      
      // Act
      await user.click(dismissButton);
      
      // Assert
      expect(onReset).toHaveBeenCalled();
    });
  });

  describe('Custom Error UI', () => {
    it('renders accessible custom error components', () => {
      // Arrange
      const CustomError = () => (
        <div role="alert" aria-live="assertive">
          <h2>Custom Error</h2>
          <button>Retry</button>
        </div>
      );

      // Act
      render(
        <ErrorBoundary fallback={<CustomError />}>
          <ThrowError />
        </ErrorBoundary>
      );

      // Assert
      const alert = screen.getByRole('alert');
      expect(alert).toHaveAttribute('aria-live', 'assertive');
      expect(screen.getByRole('heading', { name: 'Custom Error' })).toBeInTheDocument();
      expect(screen.getByRole('button', { name: 'Retry' })).toBeInTheDocument();
    });
  });
}); 