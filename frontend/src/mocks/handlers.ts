import { http, HttpResponse } from 'msw'

const API_URL = typeof process !== 'undefined' 
  ? process.env.VITE_API_URL || 'http://localhost:8080'
  : import.meta.env.VITE_API_URL || 'http://localhost:8080'

console.log('=== MSW Handlers Initialized ===')
console.log('API_URL:', API_URL)

export const handlers = [
  // Mock the initial task status check
  http.get(`${API_URL}/api/tasks/:taskId`, ({ params }) => {
    console.log('=== MSW Intercepted: /api/tasks/:taskId ===', params)
    return HttpResponse.json({
      id: params.taskId,
      status: 'completed',
      progress: 1.0,
      result: {
        name: 'test_video',
        transcript_path: `/api/download/${params.taskId}/text/timestamped_transcript.txt`,
        summary_path: `/api/download/${params.taskId}/text/summary.txt`,
        chapters_path: `/api/download/${params.taskId}/json/chapters.json`,
        overview_path: `/api/download/${params.taskId}/text/overview.txt`,
        qa_pairs_path: `/api/download/${params.taskId}/json/qa_pairs.json`,
        video_metadata_path: `/api/download/${params.taskId}/json/video_metadata.json`
      }
    })
  }),

  // Mock overview.json response
  http.get(`${API_URL}/api/download/:videoId/overview.json`, ({ params }) => {
    console.log('=== MSW Intercepted: /overview.json ===', params)
    return HttpResponse.json({
      overview: "A comprehensive introduction to artificial intelligence and machine learning concepts.",
      key_points: [
        "Definition of AI and ML",
        "Types of machine learning",
        "Common applications"
      ],
      key_questions: [
        "What is artificial intelligence?",
        "How does machine learning work?",
        "What are the main applications of AI?"
      ]
    })
  }),

  // Mock summary.txt response
  http.get(`${API_URL}/api/download/:videoId/summary.txt`, () => {
    return new HttpResponse("Mock summary content")
  }),

  // Mock transcript.txt response
  http.get(`${API_URL}/api/v1/pipelines/artifacts/:taskId/text/timestamped_transcript.txt`, () => {
    console.log('=== MSW Intercepted: /text/timestamped_transcript.txt ===');
    // Return a mock transcript with timestamps
    return new HttpResponse(`[00:00:01] This is a mock timestamped transcript.\n[00:00:05] It uses the correct file path.`)
  }),

  // Mock chapters.json response
  http.get(`${API_URL}/api/download/:videoId/chapters.json`, () => {
    return HttpResponse.json([
      {
        id: 1,
        title: 'Test Chapter',
        start_time: 0,
        end_time: 300
      }
    ])
  }),

  // Mock qa_pairs.json response
  http.get(`${API_URL}/api/download/:videoId/qa_pairs.json`, () => {
    return HttpResponse.json([
      {
        type: "MULTIPLE_CHOICE",
        question: "What is 1 + 1?",
        chapter_title: "Test Chapter",
        options: [
          {
            answer: "2",
            isCorrect: true,
            explanation: "Basic arithmetic"
          },
          {
            answer: "1",
            isCorrect: false,
            explanation: "Incorrect"
          },
          {
            answer: "3",
            isCorrect: false,
            explanation: "Incorrect"
          },
          {
            answer: "4",
            isCorrect: false,
            explanation: "Incorrect"
          }
        ],
        chapter_start: 0
      },
      {
        type: "MULTIPLE_CHOICE",
        question: "What color is the sky?",
        chapter_title: "Test Chapter",
        options: [
          {
            answer: "Blue",
            isCorrect: true,
            explanation: "The sky appears blue due to light scattering"
          },
          {
            answer: "Red",
            isCorrect: false,
            explanation: "Incorrect"
          },
          {
            answer: "Green",
            isCorrect: false,
            explanation: "Incorrect"
          },
          {
            answer: "Yellow",
            isCorrect: false,
            explanation: "Incorrect"
          }
        ],
        chapter_start: 0
      },
      {
        type: "MULTIPLE_CHOICE",
        question: "Which planet is closest to the sun?",
        chapter_title: "Test Chapter",
        options: [
          {
            answer: "Mercury",
            isCorrect: true,
            explanation: "Mercury is the first planet from the sun"
          },
          {
            answer: "Venus",
            isCorrect: false,
            explanation: "Venus is the second planet from the sun"
          },
          {
            answer: "Earth",
            isCorrect: false,
            explanation: "Earth is the third planet from the sun"
          },
          {
            answer: "Mars",
            isCorrect: false,
            explanation: "Mars is the fourth planet from the sun"
          }
        ],
        chapter_start: 0
      }
    ])
  }),

  // Mock video_metadata.json response
  http.get(`${API_URL}/api/download/:videoId/video_metadata.json`, () => {
    return HttpResponse.json({})
  })
] 