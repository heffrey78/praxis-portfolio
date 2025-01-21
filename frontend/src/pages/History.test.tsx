import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import History from './History';

const mockProcessedFolders = [
  {
    name: 'test_video',
    title: 'Test Video',
    lastModified: '2024-01-01T00:00:00.000Z',
    files: {
      transcript: '/api/download/test_video/transcript.txt',
      summary: '/api/download/test_video/summary.txt'
    }
  }
];

/**
 * Test suite for the History page component
 * Using React Testing Library for component testing
 * @see https://testing-library.com/docs/react-testing-library/intro
 */
describe('History Page', () => {
  beforeEach(() => {
    vi.resetAllMocks();
    // Mock the fetch API
    global.fetch = vi.fn();
  });

  /**
   * Test rendering of the page title using semantic queries
   * @see https://testing-library.com/docs/queries/byrole
   */
  it('should show loading state and then the title', async () => {
    // Given: A successful API response
    vi.mocked(fetch).mockResolvedValueOnce({
      ok: true,
      json: async () => mockProcessedFolders
    } as Response);

    // When: We render the component
    render(<MemoryRouter><History /></MemoryRouter>);

    // Then: Loading state should be visible initially
    expect(screen.getByRole('progressbar')).toBeInTheDocument();

    // And: The title should be visible
    expect(screen.getByRole('heading', { name: /previously processed content/i })).toBeInTheDocument();
  });

  /**
   * Test rendering of summary cards with mock data
   * Using vi.setSystemTime to control date values
   * @see https://vitest.dev/api/vi.html#vi-setsystemtime
   */
  it('should display folder information after loading', async () => {
    // Given: A successful API response
    vi.mocked(fetch).mockResolvedValueOnce({
      ok: true,
      json: async () => mockProcessedFolders
    } as Response);

    // When: We render the component
    render(<MemoryRouter><History /></MemoryRouter>);

    // Then: The content should be visible after loading
    await waitFor(() => {
      expect(screen.getByText('Test Video')).toBeInTheDocument();
      expect(screen.getByText('2 files available')).toBeInTheDocument();
      // Note: We can't test exact date string since it's relative ("X days ago")
      expect(screen.getByText(/ago$/i)).toBeInTheDocument();
    });
  });

  /**
   * Test handling of empty state
   * Using queryByRole to check for absence of elements
   * @see https://testing-library.com/docs/react-testing-library/cheatsheet
   */
  it('should show empty state message when no folders exist', async () => {
    // Given: An API response with no folders
    vi.mocked(fetch).mockResolvedValueOnce({
      ok: true,
      json: async () => []
    } as Response);

    // When: We render the component
    render(<MemoryRouter><History /></MemoryRouter>);

    // Then: Empty state message should be visible after loading
    await waitFor(() => {
      expect(screen.getByText(/no previously processed content found/i)).toBeInTheDocument();
    });
  });

  it('should handle API errors gracefully', async () => {
    // Given: A failed API response
    vi.mocked(fetch).mockRejectedValueOnce(new Error('Failed to fetch'));

    // When: We render the component
    render(<MemoryRouter><History /></MemoryRouter>);

    // Then: Loading should complete and show empty state
    await waitFor(() => {
      expect(screen.queryByRole('progressbar')).not.toBeInTheDocument();
      expect(screen.getByText(/no previously processed content found/i)).toBeInTheDocument();
    });
  });
}); 