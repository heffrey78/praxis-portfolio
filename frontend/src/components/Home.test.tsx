import { describe, it, expect, vi } from 'vitest';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { Home } from './Home';

describe('Home', () => {
  it('shows error state for invalid URL', async () => {
    const user = userEvent.setup();
    render(<Home />);

    // Fill in an invalid URL
    const urlInput = screen.getByLabelText(/youtube url/i);
    await user.type(urlInput, 'https://invalid-url.com');

    // Submit the form
    const submitButton = screen.getByRole('button', { name: /summarize video/i });
    await user.click(submitButton);

    // Check for error message
    const errorMessage = await screen.findByRole('alert');
    expect(errorMessage).toHaveTextContent('Invalid AudioVideo Compression Toolkit URL');
  });
}); 