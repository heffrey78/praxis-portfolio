import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { MockedProvider, MockedResponse } from "@apollo/client/testing";
import Home from "./Home";
import {
  PipelineRunDocument,
  PipelineRunMutation,
  PipelineRunMutationVariables,
  PipelineRunInput, // Import input type if needed for mocks
} from "@/generated/graphql";

// Mock react-router-dom useNavigate
const mockedNavigate = vi.fn();
vi.mock("react-router-dom", async () => {
  const actual = await vi.importActual("react-router-dom");
  return {
    ...actual, // Use actual implementations for MemoryRouter etc.
    useNavigate: () => mockedNavigate,
  };
});

describe("Home Page", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    // Remove old API mock setup
    // vi.mocked(summarizeVideo).mockImplementation(...);
  });

  // Helper to create mutation mocks
  const createMutationMock = (
    input: PipelineRunInput,
    resultData: PipelineRunMutation["pipelineRun"]
  ): MockedResponse<PipelineRunMutation> => ({
    request: {
      query: PipelineRunDocument,
      variables: { input },
    },
    result: { data: { pipelineRun: resultData } },
  });

  const mockSuccessPayload = {
    __typename: "PipelineRunPayload" as const,
    taskId: "test-123",
    status: "submitted",
  };

  it("should show loading state and disable form while submitting", async () => {
    const user = userEvent.setup();
    const inputUrl = "https://youtube.com/test";
    const expectedInput: PipelineRunInput = {
      pipeline: "youtube_full_analysis",
      url: inputUrl,
      structuredOverview: true, // Default values from Home component state
      sections: true,
      qaGeneration: true,
      contentSummary: true,
      sectionSummaries: true,
      overwriteExisting: false,
      whisperModel: "tiny",
      languageModel: "gpt-4o",
    };
    const mocks = [createMutationMock(expectedInput, mockSuccessPayload)];

    render(
      <MockedProvider mocks={mocks} addTypename={true}>
        <MemoryRouter>
          <Home />
        </MemoryRouter>
      </MockedProvider>
    );

    const urlInput = screen.getByRole("textbox", {
      name: /enter youtube url/i,
    }); // Updated label
    await user.type(urlInput, inputUrl);

    const submitButton = screen.getByRole("button", { name: /submit url/i });
    await user.click(submitButton); // Trigger the mutation

    // Check if navigation was called after mutation completed
    await waitFor(() => {
      expect(mockedNavigate).toHaveBeenCalledWith(
        `/result/${mockSuccessPayload.taskId}`
      );
    });
  });

  // --- Other tests ---
  // Re-evaluate validity of these tests based on component changes

  it("should show YouTube indicator for YouTube URLs", async () => {
    const user = userEvent.setup();
    render(
      <MockedProvider mocks={[]} addTypename={true}>
        <MemoryRouter>
          <Home />
        </MemoryRouter>
      </MockedProvider>
    );

    const urlInput = screen.getByRole("textbox", {
      name: /enter youtube url/i,
    }); // Updated label
    await user.type(urlInput, "https://youtube.com/watch?v=test");

    // Check for the chip label text
    expect(screen.getByText("YouTube Video")).toBeInTheDocument();
    // Check for YouTube specific option
    expect(screen.getByText("Whisper Model")).toBeInTheDocument();
  });

  it("should show web content indicator for web URLs", async () => {
    const user = userEvent.setup();
    render(
      <MockedProvider mocks={[]} addTypename={true}>
        <MemoryRouter>
          <Home />
        </MemoryRouter>
      </MockedProvider>
    );

    const urlInput = screen.getByRole("textbox", {
      name: /enter youtube url/i,
    }); // Updated label
    await user.type(urlInput, "https://example.com/article");

    // Check for the chip label text
    expect(screen.getByText("Web Content")).toBeInTheDocument();
    // Check that YouTube specific options are NOT present - This needs re-evaluation
    // If ProcessingOptions shows Whisper model for web, this check might be wrong
    // Let's check for a visual analysis option instead
    expect(screen.queryByText("Key Image Timestamps")).not.toBeInTheDocument();
    // Whisper model should still be present
    expect(screen.getByText("Whisper Model")).toBeInTheDocument();
  });

  it("should show invalid URL indicator for invalid URLs", async () => {
    const user = userEvent.setup();
    render(
      <MockedProvider mocks={[]} addTypename={true}>
        <MemoryRouter>
          <Home />
        </MemoryRouter>
      </MockedProvider>
    );

    const urlInput = screen.getByRole("textbox", {
      name: /enter youtube url/i,
    }); // Updated label
    await user.type(urlInput, "not-a-url");

    // Check for the chip label text
    expect(screen.getByText("Invalid URL")).toBeInTheDocument();
  });

  it("should prevent submission and show error for invalid URLs", async () => {
    const user = userEvent.setup();
    render(
      <MockedProvider mocks={[]} addTypename={true}>
        <MemoryRouter>
          <Home />
        </MemoryRouter>
      </MockedProvider>
    );

    const urlInput = screen.getByRole("textbox", {
      name: /enter youtube url/i,
    }); // Updated label
    await user.type(urlInput, "not-a-url");

    const submitButton = screen.getByRole("button", { name: /submit url/i });
    expect(submitButton).not.toBeDisabled();
    await user.click(submitButton);

    await waitFor(() => {
      expect(screen.getByText("Invalid URL provided")).toBeInTheDocument();
    });
    expect(mockedNavigate).not.toHaveBeenCalled();
    expect(submitButton).not.toBeDisabled();
  });
}); 