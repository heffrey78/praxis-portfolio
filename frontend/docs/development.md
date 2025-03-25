# Frontend: Vite + TypeScript Development Guide

project structure:

├── Dockerfile
├── Dockerfile.playwright
├── README.md
├── codegen.yml
├── dist
├── docs
│   ├── MSW.md
│   ├── PRD.md
│   ├── Testing.md
│   ├── development.md
│   └── quiz.md
├── e2e
│   ├── app.spec.ts
│   └── overview.spec.ts
├── eslint.config.js
├── index.html
├── nginx.conf
├── package-lock.json
├── package.json
├── playwright-report
│   ├── data
│   │   └── bc799a68c7512260b3f838d3040122d3590d2394.png
│   └── index.html
├── playwright.config.ts
├── postcss.config.js
├── public
│   ├── mockServiceWorker.js
│   └── vite.svg
├── src
│   ├── App.css
│   ├── App.test.tsx
│   ├── App.tsx
│   ├── Result.tsx
│   ├── apollo
│   │   └── client.ts
│   ├── assets
│   │   └── react.svg
│   ├── components
│   │   ├── Chapters.tsx
│   │   ├── ConfirmationDialog.tsx
│   │   ├── DownloadsSection.tsx
│   │   ├── ErrorBoundary.test.tsx
│   │   ├── ErrorBoundary.tsx
│   │   ├── LoadingSpinner.test.tsx
│   │   ├── LoadingSpinner.tsx
│   │   ├── MarkdownContent.test.tsx
│   │   ├── MarkdownContent.tsx
│   │   ├── Overview.tsx
│   │   ├── ProcessingOptions.test.tsx
│   │   ├── ProcessingOptions.tsx
│   │   ├── ProcessingStatus.tsx
│   │   ├── URLTypeIndicator.test.tsx
│   │   ├── URLTypeIndicator.tsx
│   │   ├── chapter
│   │   │   ├── ChapterAccordion.tsx
│   │   │   ├── ChapterContainer.tsx
│   │   │   ├── ChapterContent.tsx
│   │   │   ├── MarkdownContent.tsx
│   │   │   ├── ScreenshotGrid.tsx
│   │   │   └── TimeDisplay.tsx
│   │   ├── chapters
│   │   │   └── ChapterList.tsx
│   │   ├── chat
│   │   │   ├── ChatContainer.tsx
│   │   │   ├── ChatInput.tsx
│   │   │   ├── ChatMessages.tsx
│   │   │   ├── CitationList.tsx
│   │   │   └── MessageBubble.tsx
│   │   ├── downloads
│   │   │   ├── DownloadItem.tsx
│   │   │   ├── DownloadsContainer.tsx
│   │   │   └── DownloadsList.tsx
│   │   ├── layout
│   │   │   └── AppLayout.tsx
│   │   ├── overview
│   │   │   ├── ListItem.tsx
│   │   │   ├── ListSection.tsx
│   │   │   ├── OverviewContainer.tsx
│   │   │   ├── OverviewHeading.tsx
│   │   │   └── OverviewSection.tsx
│   │   ├── quiz
│   │   │   ├── ChapterList.tsx
│   │   │   ├── Confetti.tsx
│   │   │   ├── FreeResponseQuestion.tsx
│   │   │   ├── MultipleChoiceQuestion.tsx
│   │   │   ├── QuizProgress.tsx
│   │   │   ├── QuizQuestion.tsx
│   │   │   └── progress
│   │   │       ├── ChapterProgress.tsx
│   │   │       ├── ProgressBar.tsx
│   │   │       ├── QuestionProgress.tsx
│   │   │       └── StreakIndicator.tsx
│   │   └── result
│   │       ├── ContentDisplay.tsx
│   │       ├── ResultHeader.tsx
│   │       ├── SubNavigation.tsx
│   │       └── TranscriptLine.tsx
│   ├── generated
│   │   └── graphql.tsx
│   ├── graphql
│   │   ├── mutations
│   │   │   └── runPipeline.graphql
│   │   └── queries
│   │       └── pipelineStatus.graphql
│   ├── hooks
│   │   ├── useArtifact.ts
│   │   ├── useChat.ts
│   │   ├── useChatScroll.ts
│   │   ├── useQuiz.ts
│   │   ├── useQuizNavigation.ts
│   │   ├── useResultContent.ts
│   │   ├── useStepNavigation.ts
│   │   ├── useTabPersistence.ts
│   │   └── useVideoContent.ts
│   ├── index.css
│   ├── main.tsx
│   ├── mocks
│   │   ├── browser.ts
│   │   ├── handlers.ts
│   │   └── server.ts
│   ├── pages
│   │   ├── History.test.tsx
│   │   ├── History.tsx
│   │   ├── Home.test.tsx
│   │   ├── Home.tsx
│   │   ├── NotFound.tsx
│   │   ├── Result.tsx
│   │   └── result
│   │       ├── Chapters.tsx
│   │       ├── Chat.tsx
│   │       ├── Downloads.tsx
│   │       ├── Overview.tsx
│   │       ├── QuizChapterList.tsx
│   │       ├── QuizQuestion.tsx
│   │       ├── Transcript.tsx
│   │       └── TranscriptSummary.tsx
│   ├── routes.test.tsx
│   ├── routes.tsx
│   ├── store
│   │   └── quiz
│   │       └── quiz.store.ts
│   ├── test
│   │   ├── setup.ts
│   │   └── test-utils.tsx
│   ├── types
│   │   ├── chapters.ts
│   │   ├── chat.ts
│   │   ├── downloads.ts
│   │   ├── overview.ts
│   │   ├── quiz.ts
│   │   └── result.ts
│   ├── types.ts
│   ├── utils
│   │   ├── api.test.ts
│   │   ├── api.ts
│   │   ├── cn.ts
│   │   ├── debug.ts
│   │   ├── env.ts
│   │   ├── timeFormat.ts
│   │   ├── urlUtils.test.ts
│   │   └── urlUtils.ts
│   └── vite-env.d.ts
├── tailwind.config.js
├── test-results
│   ├── app-should-load-the-homepage-chromium
│   │   └── test-finished-1.png
│   └── overview-Overview-Page-displays-overview-content-correctly-chromium
│       └── test-finished-1.png
├── tsconfig.app.json
├── tsconfig.json
├── tsconfig.node.json
├── tsconfig.test.json
├── vite.config.ts
└── vitest.config.ts


## Project Overview
This is a modern stack using Vite, TypeScript, and Tailwind CSS. 

## Current Tech Stack
- Vite 5.x
- React 18
- TypeScript 5.x
- Tailwind CSS 3.x
- shadcn/ui (UI component library)
- Apollo Client (GraphQL client)
- React Router DOM
- LiveKit (Real-time video/audio)
- Zustand (State management)
- React Markdown with Remark GFM
- Chart.js & Recharts (Data visualization)
- Radix UI (Accessible UI primitives)
- Axios (HTTP client)
- Jest & Testing Library (Testing)
- ESLint & Prettier (Code quality)


## Best Practices for Building Vite Projects with React, TypeScript, and Tailwind CSS
- Use the official Vite React TypeScript template
- Keep dependencies minimal; install only needed libraries (React Router, etc.)
- Tailwind config is in tailwind.config.js; purge unused styles
- Try to maintain a flat file structure under src
- Leverage Vite's fast HMR for efficient development
- Validate inputs and display meaningful error messages
- Keep component logic simple to reduce complexity


In React development, the concept of separating components into "dumb" (presentational) and "smart" (container) components has evolved with the advent of hooks, enhancing the separation of concerns. Here's how you can implement this pattern using modern React features:

**Presentational Component:**

A presentational component focuses solely on rendering UI elements based on the props it receives, without managing state or side effects.

jsx
import React from 'react';

function PostList({ posts }) {
  return (
    <ul>
      {posts.map(post => (
        <li key={post.id}>
          <h3>{post.title}</h3>
          <p>{post.body}</p>
        </li>
      ))}
    </ul>
  );
}

export default PostList;


**Custom Hook for Data Fetching:**

Instead of using a container component, you can create a custom hook to handle data fetching and state management.

jsx
import { useState, useEffect } from 'react';

function usePosts() {
  const [posts, setPosts] = useState([]);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState(null);

  useEffect(() => {
    async function fetchPosts() {
      try {
        const response = await fetch('https://jsonplaceholder.typicode.com/posts');
        if (!response.ok) {
          throw new Error('Network response was not ok');
        }
        const data = await response.json();
        setPosts(data);
      } catch (error) {
        setError(error);
      } finally {
        setIsLoading(false);
      }
    }

    fetchPosts();
  }, []);

  return { posts, isLoading, error };
}

export default usePosts;


**Component Utilizing the Custom Hook:**

You can then create a component that uses this custom hook and passes the fetched data to the presentational component.

jsx
import React from 'react';
import usePosts from './usePosts';
import PostList from './PostList';

function PostContainer() {
  const { posts, isLoading, error } = usePosts();

  if (isLoading) return <p>Loading...</p>;
  if (error) return <p>Error: {error.message}</p>;

  return <PostList posts={posts} />;
}

export default PostContainer;


This approach maintains a clear separation of concerns by isolating data fetching logic within a custom hook and delegating UI rendering to a presentational component. This pattern enhances code readability, reusability, and testability.

For more detailed information and examples on this topic, you can refer to the following resources:

- [Separation of Concerns in React – How to Use Container and Presentational Components](https://www.freecodecamp.org/news/separation-of-concerns-react-container-and-presentational-components/)
- [Separation of concerns with React hooks](https://felixgerschau.com/react-hooks-separation-of-concerns/)
- [Container/Presentational Pattern](https://www.patterns.dev/react/presentational-container-pattern)

## For TypeScript, Node.js, Vite, and Tailwind

Code Style and Structure
- FAVOR SIMPLICITY OVER COMPLEXITY
- FAVOR READABILITY OVER BEING CONCISE
- FAVOR FUNCTIONAL PROGRAMMING OVER OBJECT ORIENTED PROGRAMMING
- FAVOR DECLARATIVE PROGRAMMING OVER IMPERATIVE PROGRAMMING
- FAVOR SHADCN/UI OVER CUSTOM CSS
- Use the shadcn/ui component library
- Use the Apollo Client for GraphQL
- Use the LiveKit for real-time video/audio
- Use the Zustand for state management
- Use the React Router for routing
- Use the React Markdown with Remark GFM for markdown rendering
- Use the Chart.js & Recharts for data visualization
- Use the Radix UI for accessible UI primitives
- Write concise, maintainable, and technically accurate TypeScript code with relevant examples.
- Use functional and declarative programming patterns; avoid classes.
- Favor iteration and modularization to adhere to DRY principles and avoid code duplication.
- Use descriptive variable names with auxiliary verbs (e.g., isLoading, hasError).
- Organize files systematically: each file should contain only related content, such as exported components, subcomponents, helpers, static content, and types.