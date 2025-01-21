import { http, HttpResponse } from 'msw'

const API_URL = typeof process !== 'undefined' 
? process.env.VITE_API_URL || 'http://localhost:8888'
: import.meta.env.VITE_API_URL || 'http://localhost:8888'

console.log('=== MSW Handlers Initialized ===')
console.log('API_URL:', API_URL)

export const handlers = [
  // Mock the initial task status check without delays for tests
  http.get(`${API_URL}/api/tasks/:taskId`, () => {
    console.log('=== MSW Intercepted: /api/tasks/:taskId ===')
    return HttpResponse.json({
      id: 'test-video-id',
      status: 'completed',
      progress: 1.0,
      result: {
        name: 'test_video',
        transcript_path: '/api/download/test-video-id_video/transcript.txt',
        summary_path: '/api/download/test-video-id_video/summary.txt',
        chapters_path: '/api/download/test-video-id_video/chapters.json',
        chapter_summaries_path: '/api/download/test-video-id_video/chapter_summaries.json',
        overview_path: '/api/download/test-video-id_video/overview.json'
      },
      error: null
    })
  }),

  // Mock overview.json response
  http.get(`${API_URL}/api/download/test-video-id_video/overview.json`, () => {
    console.log('=== MSW Intercepted: /api/download/test-video-id_video/overview.json ===')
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

  // Mock other file downloads with empty content for now
  http.get(`${API_URL}/api/download/test-video-id_video/summary.txt`, () => {
    console.log('=== MSW Intercepted: /api/download/test-video-id_video/summary.txt ===')
    return new HttpResponse("Mock summary content", {
      headers: {
        'Content-Type': 'text/plain',
        'Access-Control-Allow-Origin': '*'
      }
    })
  }),

  http.get(`${API_URL}/api/download/test-video-id_video/transcript.txt`, () => {
    console.log('=== MSW Intercepted: /api/download/test-video-id_video/transcript.txt ===')
    return new HttpResponse("Mock transcript content", {
      headers: {
        'Content-Type': 'text/plain',
        'Access-Control-Allow-Origin': '*'
      }
    })
  }),

  http.get(`${API_URL}/api/download/test-video-id_video/chapters.json`, () => {
    console.log('=== MSW Intercepted: /api/download/test-video-id_video/chapters.json ===')
    return HttpResponse.json([], {
      headers: {
        'Access-Control-Allow-Origin': '*'
      }
    })
  }),

  http.get(`${API_URL}/api/download/test-video-id_video/qa_pairs.json`, () => {
    console.log('=== MSW Intercepted: /api/download/test-video-id_video/qa_pairs.json ===')
    return HttpResponse.json([], {
      headers: {
        'Access-Control-Allow-Origin': '*'
      }
    })
  }),

  http.get(`${API_URL}/api/download/test-video-id_video/video_metadata.json`, () => {
    console.log('=== MSW Intercepted: /api/download/test-video-id_video/video_metadata.json ===')
    return HttpResponse.json({}, {
      headers: {
        'Access-Control-Allow-Origin': '*'
      }
    })
  }),

  // Handle CORS preflight
  http.options('*', () => {
    console.log('=== MSW Intercepted: CORS Preflight ===')
    return new HttpResponse(null, {
      headers: {
        'Access-Control-Allow-Origin': '*',
        'Access-Control-Allow-Methods': 'GET, POST, OPTIONS',
        'Access-Control-Allow-Headers': '*'
      }
    })
  })
] 