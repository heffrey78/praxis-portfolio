import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import {
  ApolloClient,
  InMemoryCache,
  ApolloProvider,
  ApolloLink,
  Observable,
} from "@apollo/client";
import History from "./History";
import {
  PipelineStatusDocument,
  PipelineResultPayload,
} from "@/generated/graphql";

// Define mock data structure based on PipelineResultPayload array
const mockProcessedPayload: PipelineResultPayload[] = [
  {
    __typename: "PipelineResultPayload",
    taskId: "test-123",
    pipelineId: "youtube-pipeline",
    createdAt: "2024-01-01T00:00:00.000Z",
    status: "completed",
    error: null,
    params: { url: "youtube.com/watch?v=123" }, // Example params
    steps: [
      // Add example steps if needed for testing logic within History component
      {
        __typename: "StepProgressPayload",
        name: "transcribe",
        plugin: "whisper",
        status: "completed",
        startTime: 1672531200,
        endTime: 1672531260,
        error: null,
        artifacts: [
          {
            __typename: "ArtifactEntry",
            name: "transcript.txt",
            info: {
              __typename: "ArtifactInfo",
              path: "/api/download/test-123/transcript.txt",
              type: "text",
              size: 1024,
            },
          },
        ],
      },
      {
        __typename: "StepProgressPayload",
        name: "summarize",
        plugin: "claude",
        status: "completed",
        startTime: 1672531260,
        endTime: 1672531320,
        error: null,
        artifacts: [
          {
            __typename: "ArtifactEntry",
            name: "summary.txt",
            info: {
              __typename: "ArtifactInfo",
              path: "/api/download/test-123/summary.txt",
              type: "text",
              size: 512,
            },
          },
        ],
      },
    ],
    artifacts: [], // Top-level artifacts if any
  },
];

/**
 * Test suite for the History page component
 * Using React Testing Library for component testing
 * @see https://testing-library.com/docs/react-testing-library/intro
 */
describe("History Page", () => {
  beforeEach(() => {
    vi.resetAllMocks();
  });

  /**
   * Test rendering of the page title using semantic queries
   * @see https://testing-library.com/docs/queries/byrole
   */
  it("should show loading state and then the title", async () => {
    // Given: Setup mock link to return empty data for PipelineStatus
    const mockLink = new ApolloLink((operation) => {
      return new Observable((observer) => {
        if (operation.operationName === "PipelineStatus") {
          // Simulate successful response with empty data
          observer.next({ data: { pipelineStatus: [] } });
          observer.complete();
        } else {
          // Handle other operations or just complete if unexpected
          observer.complete();
        }
      });
    });

    const testClient = new ApolloClient({
      link: mockLink,
      cache: new InMemoryCache({ addTypename: true }), // Add typename required by cache
    });

    // Use standard ApolloProvider with the test client
    render(
      <ApolloProvider client={testClient}>
        <MemoryRouter>
          <History />
        </MemoryRouter>
      </ApolloProvider>
    );

    // Initial state check
    expect(screen.getByRole("progressbar")).toBeInTheDocument();

    // Wait for title (implies loading finished and data processed)
    await waitFor(() => {
      expect(screen.queryByRole("progressbar")).not.toBeInTheDocument();
      expect(
        screen.getByRole("heading", { name: /History/i })
      ).toBeInTheDocument();
      // Check that the empty message isn't shown here
      expect(screen.queryByText(/No History Found/i)).not.toBeInTheDocument();
    });
  });

  /**
   * Test handling of empty state
   * Using queryByRole to check for absence of elements
   * @see https://testing-library.com/docs/react-testing-library/cheatsheet
   */
  it("should show empty state message when no folders exist", async () => {
    // Given: Mock link returning empty data for PipelineStatus
    const mockLink = new ApolloLink((operation) => {
      return new Observable((observer) => {
        if (operation.operationName === "PipelineStatus") {
          observer.next({ data: { pipelineStatus: [] } });
          observer.complete();
        } else {
          observer.complete();
        }
      });
    });

    const testClient = new ApolloClient({
      link: mockLink,
      cache: new InMemoryCache({ addTypename: true }),
    });

    render(
      <ApolloProvider client={testClient}>
        <MemoryRouter>
          <History />
        </MemoryRouter>
      </ApolloProvider>
    );

    // Initial loading state might flash briefly
    // Use waitFor to ensure loading finishes and empty state appears
    await waitFor(() => {
      expect(
        screen.getByText(/No previously processed content found/i)
      ).toBeInTheDocument();
      expect(screen.queryByRole("progressbar")).not.toBeInTheDocument();
    });
  });

  it("should handle API errors gracefully", async () => {
    // Given: Mock link simulating a network error for PipelineStatus
    const mockLink = new ApolloLink((operation) => {
      return new Observable((observer) => {
        if (operation.operationName === "PipelineStatus") {
          // Simulate a network error
          observer.error(new Error("Network Error simulation"));
        } else {
          observer.complete();
        }
      });
    });

    const testClient = new ApolloClient({
      link: mockLink,
      cache: new InMemoryCache({ addTypename: true }),
    });

    render(
      <ApolloProvider client={testClient}>
        <MemoryRouter>
          <History />
        </MemoryRouter>
      </ApolloProvider>
    );

    // Wait for the component to handle the error and show the empty/error state
    await waitFor(() => {
      expect(screen.getByText(/No History Found/i)).toBeInTheDocument();
      expect(screen.queryByRole("progressbar")).not.toBeInTheDocument();
    });
  });
}); 