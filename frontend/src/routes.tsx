import { createBrowserRouter, Navigate } from 'react-router-dom';
import App from './App';
import { lazy } from 'react';

const History = lazy(() => import('./pages/History'));
const Home = lazy(() => import('./pages/Home'));
const NotFound = lazy(() => import('./pages/NotFound'));
const Result = lazy(() => import('./pages/Result'));
const Overview = lazy(() => import('./pages/result/Overview'));
const TranscriptSummary = lazy(() => import('./pages/result/TranscriptSummary'));
const Chapters = lazy(() => import('./pages/result/Chapters'));
const Transcript = lazy(() => import('./pages/result/Transcript'));
const Downloads = lazy(() => import('./pages/result/Downloads'));
const Chat = lazy(() => import('./pages/result/Chat'));
const QuizChapterList = lazy(() => import('./pages/result/QuizChapterList'));
const QuizQuestion = lazy(() => import('./pages/result/QuizQuestion'));

export const router = createBrowserRouter([
  {
    path: '/',
    element: <App />,
    errorElement: <NotFound />,
    children: [
      {
        path: '/',
        element: <Home />,
      },
      {
        path: '/history',
        element: <History />,
      },
      {
        path: '/result/:id',
        element: <Result />,
        children: [
          {
            path: '',
            element: <Navigate to="overview" replace />,
          },
          {
            path: 'overview',
            element: <Overview />,
          },
          {
            path: 'transcript-summary',
            element: <TranscriptSummary />,
          },
          {
            path: 'chapters',
            element: <Chapters />,
          },
          {
            path: 'transcript',
            element: <Transcript />,
          },
          {
            path: 'downloads',
            element: <Downloads />,
          },
          {
            path: 'chat',
            element: <Chat />,
          },
          {
            path: 'quiz',
            children: [
              {
                path: '',
                element: <QuizChapterList />,
              },
              {
                path: 'chapters/:chapterTitle/questions/:questionIndex',
                element: <QuizQuestion key={window.location.pathname} />,
              }
            ],
          },
        ],
      },
    ],
  },
]); 