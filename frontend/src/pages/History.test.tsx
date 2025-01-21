import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen } from '../test/test-utils';
import History from './History';

/**
 * Test suite for the History page component
 * Using React Testing Library for component testing
 * @see https://testing-library.com/docs/react-testing-library/intro
 */
describe('History Page', () => {
  beforeEach(() => {
    vi.resetAllMocks();
  });

  /**
   * Test rendering of the page title using semantic queries
   * @see https://testing-library.com/docs/queries/byrole
   */
  it('renders page title', () => {
    render(<History />);
    expect(screen.getByRole('heading', { name: /summary history/i })).toBeInTheDocument();
  });

  /**
   * Test rendering of summary cards with mock data
   * Using vi.setSystemTime to control date values
   * @see https://vitest.dev/api/vi.html#vi-setsystemtime
   */
  it('displays summary cards with correct information', () => {
    const mockDate = new Date('2024-01-01');
    vi.setSystemTime(mockDate);

    render(<History />);

    // Verify all card content is rendered
    expect(screen.getByText('Test Video')).toBeInTheDocument();
    expect(screen.getByText('Test summary')).toBeInTheDocument();
    expect(screen.getByText('https://youtube.com/watch?v=123')).toBeInTheDocument();
    expect(screen.getByText(mockDate.toLocaleDateString())).toBeInTheDocument();
  });

  /**
   * Test handling of empty state
   * Using queryByRole to check for absence of elements
   * @see https://testing-library.com/docs/react-testing-library/cheatsheet
   */
  it('handles empty summary list', () => {
    render(<History />);
    expect(screen.getByRole('heading', { name: /summary history/i })).toBeInTheDocument();
    expect(screen.queryByRole('article')).not.toBeInTheDocument();
  });
}); 