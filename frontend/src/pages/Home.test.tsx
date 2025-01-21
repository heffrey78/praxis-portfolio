import { describe, it, expect, vi } from 'vitest';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import Home from './Home';
import { summarizeVideo, type TaskResponse } from '../utils/api';

vi.mock('../utils/api', () => ({
  summarizeVideo: vi.fn(),
  fetchContent: vi.fn().mockResolvedValue('Test summary content'),
  fetchChapters: vi.fn().mockResolvedValue([{ title: 'Chapter 1', summary: 'Chapter 1 summary' }])
}));

describe('Home Page', () => {
  it('should show loading indicator and disable form while processing video', async () => {
    // Given: A mocked video processing response
    const user = userEvent.setup();
    vi.mocked(summarizeVideo).mockImplementation(async (_, __, onProgress) => {
      if (onProgress) onProgress(0.5);
      await new Promise(resolve => setTimeout(resolve, 100));
      return {
        id: 'test-123',
        status: 'processing',
        progress: 0.5,
        error: null,
        result: {
          name: 'test_video',
          transcript_path: '/api/download/test_video/transcript.txt',
          summary_path: '/api/download/test_video/summary.txt',
          chapters_path: '/api/download/test_video/chapters.json',
          chapter_summaries_path: '/api/download/test_video/chapter_summaries.json',
          metadata_path: '/api/download/test_video/metadata.json',
          screenshots_metadata: '/api/download/test_video/screenshots.json',
          overview_path: '/api/download/test_video/overview.json'
        }
      } as TaskResponse;
    });

    // When: We render the component and submit a URL
    render(<MemoryRouter><Home /></MemoryRouter>);
    
    const urlInput = screen.getByRole('textbox', { name: /audiovideo compression toolkit url/i });
    await user.type(urlInput, 'https://youtube.com/test');
    
    const submitButton = screen.getByRole('button', { name: /submit url/i });
    await user.click(submitButton);

    // Then: The loading state should be visible and form should be disabled
    await waitFor(() => {
      expect(screen.getByRole('progressbar')).toBeInTheDocument();
      expect(submitButton).toBeDisabled();
      expect(urlInput).toBeDisabled();
    });
  });
}); 