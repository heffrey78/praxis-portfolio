import { http, HttpResponse, graphql } from "msw";
import {
  PipelineStatusQuery,
  PipelineStatusQueryVariables,
  PipelineResultPayload,
} from "@/generated/graphql";

const API_URL =
  typeof process !== "undefined"
    ? process.env.VITE_API_URL || "http://localhost:8080"
    : import.meta.env.VITE_API_URL || "http://localhost:8080";

console.log("=== MSW Handlers Initialized ===");
console.log("API_URL:", API_URL);

// Define a type for the PipelineStatus query response for MSW
// This is based on the generated PipelineStatusQuery type
// but simplified for what MSW needs to return for the 'data' part.
interface MockPipelineStatusData {
  pipelineStatus: PipelineResultPayload[];
}

export const handlers = [
  // Mock the initial task status check
  http.get(`${API_URL}/api/tasks/:taskId`, ({ params }) => {
    console.log("=== MSW Intercepted: /api/tasks/:taskId ===", params);
    return HttpResponse.json({
      id: params.taskId,
      status: "completed",
      progress: 1.0,
      result: {
        name: "test_video",
        transcript_path: `/api/download/${params.taskId}/text/timestamped_transcript.txt`,
        summary_path: `/api/download/${params.taskId}/text/summary.txt`,
        chapters_path: `/api/download/${params.taskId}/json/chapters.json`,
        overview_path: `/api/download/${params.taskId}/text/overview.txt`,
        qa_pairs_path: `/api/download/${params.taskId}/json/qa_pairs.json`,
        video_metadata_path: `/api/download/${params.taskId}/json/video_metadata.json`,
      },
    });
  }),
  // Mock overview.json response (download path - keep for potential other uses)
  http.get(`${API_URL}/api/download/:videoId/overview.json`, ({ params }) => {
    console.log(
      "=== MSW Intercepted: /api/download/:videoId/overview.json ===",
      params
    );
    return HttpResponse.json({
      overview:
        "A comprehensive introduction to artificial intelligence and machine learning concepts.",
      key_points: [
        "Definition of AI and ML",
        "Types of machine learning",
        "Common applications",
      ],
      key_questions: [
        "What is artificial intelligence?",
        "How does machine learning work?",
        "What are the main applications of AI?",
      ],
    });
  }),
  // Mock summary.txt response (download path)
  http.get(`${API_URL}/api/download/:videoId/summary.txt`, () => {
    return new HttpResponse("Mock summary content");
  }),
  // Mock transcript.txt response (artifacts path)
  http.get(
    `${API_URL}/api/v1/pipelines/artifacts/:taskId/text/timestamped_transcript.txt`,
    () => {
      console.log("=== MSW Intercepted: /text/timestamped_transcript.txt ===");
      // Return a mock transcript with timestamps
      return new HttpResponse(
        `[00:00:01] This is a mock timestamped transcript.\n[00:00:05] It uses the correct file path.`
      );
    }
  ),
  // Mock chapters.json response (download path)
  http.get(`${API_URL}/api/download/:videoId/chapters.json`, () => {
    return HttpResponse.json([
      {
        id: 1,
        title: "Test Chapter",
        start_time: 0,
        end_time: 300,
      },
    ]);
  }),
  // Mock qa_pairs.json response (download path)
  http.get(`${API_URL}/api/download/:videoId/qa_pairs.json`, () => {
    return HttpResponse.json([
      {
        type: "MULTIPLE_CHOICE",
        question: "What is 1 + 1?",
        chapter_title: "Test Chapter",
        options: [
          { answer: "2", isCorrect: true, explanation: "Basic arithmetic" },
          { answer: "1", isCorrect: false, explanation: "Incorrect" },
          { answer: "3", isCorrect: false, explanation: "Incorrect" },
          { answer: "4", isCorrect: false, explanation: "Incorrect" },
        ],
        chapter_start: 0,
      },
      {
        type: "MULTIPLE_CHOICE",
        question: "What color is the sky?",
        chapter_title: "Test Chapter",
        options: [
          {
            answer: "Blue",
            isCorrect: true,
            explanation: "The sky appears blue due to light scattering",
          },
          {
            answer: "Red",
            isCorrect: false,
            explanation: "Incorrect",
          },
          {
            answer: "Green",
            isCorrect: false,
            explanation: "Incorrect",
          },
          {
            answer: "Yellow",
            isCorrect: false,
            explanation: "Incorrect",
          },
        ],
        chapter_start: 0,
      },
      {
        type: "MULTIPLE_CHOICE",
        question: "Which planet is closest to the sun?",
        chapter_title: "Test Chapter",
        options: [
          {
            answer: "Mercury",
            isCorrect: true,
            explanation: "Mercury is the first planet from the sun",
          },
          {
            answer: "Venus",
            isCorrect: false,
            explanation: "Venus is the second planet from the sun",
          },
          {
            answer: "Earth",
            isCorrect: false,
            explanation: "Earth is the third planet from the sun",
          },
          {
            answer: "Mars",
            isCorrect: false,
            explanation: "Mars is the fourth planet from the sun",
          },
        ],
        chapter_start: 0,
      },
    ]);
  }),
  // Mock for overview.txt response (download path - keep for potential other uses)
  http.get(
    `${API_URL}/api/download/:videoId/text/overview.txt`,
    ({ params }) => {
      console.log(
        "=== MSW Intercepted: /api/download/:videoId/text/overview.txt ===",
        params
      );
      return new HttpResponse(
        `This is a mock text overview for ${params.videoId}. It is used as a fallback.`
      );
    }
  ),
  // Mock video_metadata.json response (download path)
  http.get(
    `${API_URL}/api/download/:videoId/video_metadata.json`,
    ({ params }) => {
      console.log(
        "=== MSW Intercepted: /api/download/:videoId/video_metadata.json ===",
        params
      );
      return HttpResponse.json({
        title: `Mock Video Title for ${params.videoId}`,
        duration: 600,
        thumbnail_url:
          "https://via.placeholder.com/1280x720.png?text=Mock+Video+Thumbnail",
        channel_title: "Mock Channel",
        upload_date: "2023-01-01",
      });
    }
  ),
  // Mock for the specific video_metadata.json path used by Result/Overview pages
  http.get(
    `${API_URL}/api/v1/pipelines/artifacts/:taskId/video_metadata.json`,
    ({ params }) => {
      console.log(
        "=== MSW Intercepted: /api/v1/pipelines/artifacts/:taskId/video_metadata.json ===",
        params
      );
      // Ensure taskId matches the test data
      const taskId =
        params.taskId === "test-video-id"
          ? "test-video-id"
          : "unknown-video-id";
      return HttpResponse.json({
        title: `Mock Video Title for ${taskId}`,
        duration: 600,
        thumbnail_url:
          "https://via.placeholder.com/1280x720.png?text=Mock+Video+Thumbnail",
        channel_title: "Mock Channel",
        upload_date: "2023-01-01",
      });
    }
  ),
  // --- ADDED Handlers for missing artifact paths ---
  http.get(
    `${API_URL}/api/v1/pipelines/artifacts/:taskId/json/overview.json`,
    ({ params }) => {
      console.log(
        "=== MSW Intercepted: /api/v1/pipelines/artifacts/:taskId/json/overview.json ===",
        params
      );
      // Return mock JSON data matching the OverviewType structure
      return HttpResponse.json({
        overview: "This is a short summary extracted from the mock data.", // Correct field name
        key_points: ["Mock key point 1", "Mock key point 2"], // Add mock data
        key_questions: ["Mock key question 1?", "Mock key question 2?"], // Add mock data
        // Removed title, summary, sections fields
      });
    }
  ),
  http.get(
    `${API_URL}/api/v1/pipelines/artifacts/:taskId/text/overview.txt`,
    ({ params }) => {
      console.log(
        "=== MSW Intercepted: /api/v1/pipelines/artifacts/:taskId/text/overview.txt ===",
        params
      );
      // Return mock text data for the overview (used as fallback)
      return new HttpResponse(
        `Mock Text Overview\n\nSection 1: Content for section 1.\nSection 2: Content for section 2.`
      );
    }
  ),
  // --- End of ADDED Handlers ---

  // GraphQL Handler for PipelineStatus
  graphql.query<MockPipelineStatusData, PipelineStatusQueryVariables>(
    "PipelineStatus",
    ({ variables }) => {
      const { taskId } = variables;
      console.log("=== MSW Intercepted GraphQL Query: PipelineStatus ===", {
        taskId,
      });

      // Specific mock for the test video ID
      if (taskId === "test-video-id") {
        return HttpResponse.json({
          data: {
            pipelineStatus: [
              {
                __typename: "PipelineResultPayload",
                taskId: "test-video-id",
                pipelineId: "youtube-full-analysis",
                createdAt: new Date().toISOString(),
                status: "completed", // Set to completed so overview attempts to load
                error: null,
                params: { url: "https://www.youtube.com/watch?v=test" },
                steps: [
                  {
                    __typename: "StepProgressPayload",
                    name: "transcription",
                    plugin: "whisper",
                    status: "completed",
                    startTime: Date.now() / 1000 - 60,
                    endTime: Date.now() / 1000 - 30,
                    error: null,
                    artifacts: [],
                  },
                  {
                    __typename: "StepProgressPayload",
                    name: "overview_generation",
                    plugin: "claude",
                    status: "completed",
                    startTime: Date.now() / 1000 - 30,
                    endTime: Date.now() / 1000,
                    error: null,
                    artifacts: [],
                  },
                ],
                // Simulate available artifacts (paths don't strictly matter here, just presence)
                artifacts: [
                  {
                    __typename: "ArtifactEntry",
                    name: "overview.json",
                    info: {
                      path: "mock/path/overview.json",
                      type: "json",
                      size: 100,
                    },
                  },
                  {
                    __typename: "ArtifactEntry",
                    name: "overview.txt",
                    info: {
                      path: "mock/path/overview.txt",
                      type: "text",
                      size: 100,
                    },
                  },
                  // Add others if needed by components
                ],
              },
            ],
          },
        });
      }

      // Fallback for other taskIds
      return HttpResponse.json({
        data: {
          pipelineStatus: [
            {
              __typename: "PipelineResultPayload",
              taskId: taskId || "unknown-task",
              pipelineId: "unknown-pipeline",
              createdAt: new Date().toISOString(),
              status: "pending", // Default to pending if not the test ID
              error: null,
              params: {},
              steps: [],
              artifacts: [],
            },
          ],
        },
      });
    }
  ),
];
