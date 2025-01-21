import { describe, it, expect } from 'vitest';
import { render, screen } from '../test/test-utils';
import { LoadingSpinner } from './LoadingSpinner';

describe('LoadingSpinner', () => {
  describe('Accessibility', () => {
    it('provides accessible loading indicator with default label', () => {
      // Arrange
      render(<LoadingSpinner />);

      // Act
      const spinner = screen.getByRole('status');

      // Assert
      expect(spinner).toHaveAttribute('aria-live', 'polite');
      expect(screen.getByLabelText('Loading')).toBeInTheDocument();
    });

    it('supports custom accessibility labels', () => {
      // Arrange
      const customLabel = 'Processing video';
      
      // Act
      render(<LoadingSpinner aria-label={customLabel} />);

      // Assert
      expect(screen.getByLabelText(customLabel)).toBeInTheDocument();
    });

    it('announces loading state to screen readers', () => {
      // Arrange
      render(<LoadingSpinner />);

      // Act
      const status = screen.getByRole('status');

      // Assert
      expect(status).toHaveAttribute('aria-live', 'polite');
      expect(screen.getByLabelText('Loading')).toBeInTheDocument();
    });
  });

  describe('Visual Feedback', () => {
    it('indicates indeterminate progress state', () => {
      // Arrange
      render(<LoadingSpinner />);

      // Act
      const progressIndicator = screen.getByRole('progressbar');

      // Assert
      expect(progressIndicator).toHaveAttribute('aria-valuemin', '0');
      expect(progressIndicator).toHaveAttribute('aria-valuemax', '100');
      expect(progressIndicator).not.toHaveAttribute('aria-valuenow');
    });

    it('maintains visibility for screen readers during animation', () => {
      // Arrange
      render(<LoadingSpinner />);

      // Act
      const progressIndicator = screen.getByRole('progressbar');

      // Assert
      expect(progressIndicator).not.toHaveAttribute('aria-hidden');
      expect(progressIndicator).toBeVisible();
    });
  });

  describe('Customization', () => {
    it('accepts size prop while maintaining accessibility', () => {
      // Arrange
      const customSize = 60;

      // Act
      render(<LoadingSpinner size={customSize} />);

      // Assert
      const progressIndicator = screen.getByRole('progressbar');
      expect(progressIndicator).toBeVisible();
      expect(progressIndicator).toHaveAttribute('aria-label');
    });

    it('preserves accessibility with custom styling', () => {
      // Arrange
      const customClass = 'custom-spinner';

      // Act
      render(<LoadingSpinner className={customClass} />);

      // Assert
      const container = screen.getByRole('status');
      expect(container).toHaveClass(customClass);
      expect(screen.getByRole('progressbar')).toHaveAttribute('aria-label');
    });
  });
}); 