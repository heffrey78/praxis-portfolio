import { describe, it, expect, vi } from 'vitest';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import Home from './Home';
import { summarizeVideo } from '../utils/api';

vi.mock('../utils/api', () => ({
  summarizeVideo: vi.fn(),
  fetchContent: vi.fn().mockResolvedValue('Test summary content'),
  fetchChapters: vi.fn().mockResolvedValue([{ title: 'Chapter 1', summary: 'Chapter 1 summary' }])
}));

describe('Home Page', () => {
  it('shows processing state while generating summary', async () => {
    const user = userEvent.setup();
    
    // Mock the summarizeVideo function to simulate polling with delay
    vi.mocked(summarizeVideo).mockImplementation(async (_, __, onProgress) => {
      // Simulate initial delay
      await new Promise(resolve => setTimeout(resolve, 100));
      
      // Simulate progress updates
      if (onProgress) {
        onProgress(0.5);
      }

      // Simulate API delay
      await new Promise(resolve => setTimeout(resolve, 100));
      
      return {
        id: 'test-123',
        status: 'processing' as const,
        progress: 0.5,
        error: null,
        result: {
          name: 'test_video',
          transcript_path: '/api/download/test_video/transcript.txt',
          summary_path: '/api/download/test_video/summary.txt',
          chapters_path: '/api/download/test_video/chapters.json',
          chapter_summaries_path: '/api/download/test_video/chapter_summaries.json',
          metadata_path: '/api/download/test_video/metadata.json',
          screenshots_metadata: '/api/download/test_video/screenshots.json'
        }
      };
    });

    render(<Home />);

    // Fill in the URL
    const urlInput = screen.getByRole('textbox', { name: /youtube url/i });
    await user.type(urlInput, 'https://youtube.com/test');

    // Submit the form
    const submitButton = screen.getByRole('button', { name: /submit url for processing/i });
    await user.click(submitButton);

    // Wait for loading state
    await waitFor(() => {
      const form = screen.getByRole('form');
      expect(form).toHaveAttribute('data-loading', 'true');
      expect(form).toHaveAttribute('aria-disabled', 'true');
    });

    // Verify the submit button is disabled
    expect(submitButton).toBeDisabled();
  });
}); 