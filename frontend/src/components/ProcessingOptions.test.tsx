import { describe, it, expect, vi } from 'vitest';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import ProcessingOptions from './ProcessingOptions';

describe('ProcessingOptions', () => {
  const defaultProps = {
    options: {
      overview: true,
      transcriptSummary: true,
      chapters: true,
      chapterSummary: true,
      qaGeneration: true,
      overwrite: false,
      keyImageTimeStamps: false,
      mainSpeakerDetection: false,
      ocrText: false
    },
    onOptionChange: vi.fn(),
    whisperModel: 'tiny',
    onWhisperModelChange: vi.fn(),
    languageModel: 'gpt-4o',
    onLanguageModelChange: vi.fn()
  };

  it('should show all options for YouTube URLs', () => {
    render(<ProcessingOptions {...defaultProps} urlType="youtube" />);

    // Basic features should be visible
    expect(screen.getByText("Structured Overview")).toBeInTheDocument();
    expect(screen.getByText("Content Summary")).toBeInTheDocument();
    expect(screen.getByText("Sections")).toBeInTheDocument();

    // Visual analysis should be visible
    expect(screen.getByText("Visual Analysis")).toBeInTheDocument();
    expect(screen.getByText("Key Image Timestamps")).toBeInTheDocument();
    expect(screen.getByText("Main Speaker Detection")).toBeInTheDocument();

    // Model selections should be visible (using getByText for the <p> tags)
    expect(screen.getByText("Whisper Model")).toBeInTheDocument();
    expect(screen.getByText("Language Model")).toBeInTheDocument();
    // Optionally, check for the Select component itself
    expect(screen.getAllByRole("combobox").length).toBeGreaterThanOrEqual(2);
  });

  it('should hide YouTube-specific options for web URLs', () => {
    render(<ProcessingOptions {...defaultProps} urlType="web" />);

    // Basic features should be visible
    expect(screen.getByText("Structured Overview")).toBeInTheDocument();
    expect(screen.getByText("Content Summary")).toBeInTheDocument();
    expect(screen.getByText("Sections")).toBeInTheDocument();

    // Visual analysis should not be visible
    expect(screen.queryByText("Visual Analysis")).not.toBeInTheDocument();
    expect(screen.queryByText("Key Image Timestamps")).not.toBeInTheDocument();
    expect(
      screen.queryByText("Main Speaker Detection")
    ).not.toBeInTheDocument();

    // Model selections should *still* be visible for web URLs
    expect(screen.getByText("Whisper Model")).toBeInTheDocument();
    expect(screen.getByText("Language Model")).toBeInTheDocument();
    expect(screen.getAllByRole("combobox").length).toBeGreaterThanOrEqual(2);
  });

  it('should toggle options when clicked', async () => {
    const user = userEvent.setup();
    const onOptionChange = vi.fn();

    render(
      <ProcessingOptions
        {...defaultProps}
        onOptionChange={onOptionChange}
        urlType="web"
      />
    );

    // Find the switch associated with the label differently
    const overviewSwitch = screen.getByRole("checkbox", {
      name: /Structured Overview/i,
    });
    await user.click(overviewSwitch);

    expect(onOptionChange).toHaveBeenCalledWith("overview", false);
  });

  it('should show tooltips with helpful descriptions', async () => {
    const user = userEvent.setup();
    render(<ProcessingOptions {...defaultProps} urlType="web" />);
    
    const overviewLabel = screen.getByText('Structured Overview');
    await user.hover(overviewLabel);
    
    await waitFor(() => {
      expect(screen.getByRole('tooltip')).toHaveTextContent(
        'Generate a structured overview with key points and questions'
      );
    });
  });
}); 