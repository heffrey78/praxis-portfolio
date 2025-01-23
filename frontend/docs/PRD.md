# AudioVideo Compression Toolkit Frontend: Vite + TypeScript + Tailwind CSS

Project structure:

Directory structure:
└── frontend/
    ├── README.md
    ├── Dockerfile
    ├── Dockerfile.playwright
    ├── eslint.config.js
    ├── index.html
    ├── nginx.conf
    ├── package.json
    ├── playwright.config.ts
    ├── postcss.config.js
    ├── tailwind.config.js
    ├── tsconfig.app.json
    ├── tsconfig.json
    ├── tsconfig.node.json
    ├── vite.config.ts
    ├── vitest.config.ts
    ├── docs/
    │   ├── PRD.md
    │   └── Testing.md
    ├── e2e/
    │   └── app.spec.ts
    ├── public/
    ├── src/
    │   ├── App.css
    │   ├── App.test.tsx
    │   ├── App.tsx
    │   ├── index.css
    │   ├── main.tsx
    │   ├── routes.test.tsx
    │   ├── routes.tsx
    │   ├── types.ts
    │   ├── vite-env.d.ts
    │   ├── assets/
    │   ├── components/
    │   │   ├── ConfirmationDialog.tsx
    │   │   ├── DownloadsSection.tsx
    │   │   ├── ErrorBoundary.test.tsx
    │   │   ├── ErrorBoundary.tsx
    │   │   ├── Home.test.tsx
    │   │   ├── LoadingSpinner.test.tsx
    │   │   ├── LoadingSpinner.tsx
    │   │   ├── MarkdownContent.tsx
    │   │   ├── ProcessingOptions.tsx
    │   │   ├── ProcessingStatus.tsx
    │   │   ├── chapter/
    │   │   │   ├── ChapterAccordion.tsx
    │   │   │   ├── ChapterContainer.tsx
    │   │   │   ├── ChapterContent.tsx
    │   │   │   ├── MarkdownContent.tsx
    │   │   │   ├── ScreenshotGrid.tsx
    │   │   │   └── TimeDisplay.tsx
    │   │   ├── chat/
    │   │   │   ├── ChatContainer.tsx
    │   │   │   ├── ChatInput.tsx
    │   │   │   ├── ChatMessages.tsx
    │   │   │   ├── CitationList.tsx
    │   │   │   └── MessageBubble.tsx
    │   │   ├── downloads/
    │   │   │   ├── DownloadItem.tsx
    │   │   │   ├── DownloadsContainer.tsx
    │   │   │   └── DownloadsList.tsx
    │   │   ├── layout/
    │   │   │   └── AppLayout.tsx
    │   │   ├── overview/
    │   │   │   ├── ListItem.tsx
    │   │   │   ├── ListSection.tsx
    │   │   │   ├── OverviewContainer.tsx
    │   │   │   ├── OverviewHeading.tsx
    │   │   │   └── OverviewSection.tsx
    │   │   ├── quiz/
    │   │   │   ├── ChapterList.tsx
    │   │   │   ├── QuizContainer.tsx
    │   │   │   ├── QuizProgress.tsx
    │   │   │   └── QuizQuestion.tsx
    │   │   └── result/
    │   │       ├── ContentDisplay.tsx
    │   │       ├── ResultHeader.tsx
    │   │       ├── SubNavigation.tsx
    │   │       └── TranscriptLine.tsx
    │   ├── hooks/
    │   │   ├── useChat.ts
    │   │   ├── useChatScroll.ts
    │   │   ├── useQuiz.ts
    │   │   ├── useQuizNavigation.ts
    │   │   ├── useResultContent.ts
    │   │   ├── useTabPersistence.ts
    │   │   ├── useTranscriptNavigation.ts
    │   │   └── useVideoContent.ts
    │   ├── mocks/
    │   │   ├── browser.ts
    │   │   ├── handlers.test.ts
    │   │   ├── handlers.ts
    │   │   └── server.ts
    │   ├── pages/
    │   │   ├── History.test.tsx
    │   │   ├── History.tsx
    │   │   ├── Home.test.tsx
    │   │   ├── Home.tsx
    │   │   ├── NotFound.tsx
    │   │   ├── Result.tsx
    │   │   └── result/
    │   │       ├── Chapters.tsx
    │   │       ├── Chat.tsx
    │   │       ├── Downloads.tsx
    │   │       ├── Overview.tsx
    │   │       ├── Quiz.tsx
    │   │       ├── Transcript.tsx
    │   │       └── TranscriptSummary.tsx
    │   ├── test/
    │   │   ├── setup.ts
    │   │   └── test-utils.tsx
    │   ├── types/
    │   │   ├── chapter.ts
    │   │   ├── chat.ts
    │   │   ├── downloads.ts
    │   │   ├── overview.ts
    │   │   ├── quiz.ts
    │   │   └── result.ts
    │   └── utils/
    │       ├── api.test.ts
    │       ├── api.ts
    │       ├── env.ts
    │       └── timeFormat.ts
    ├── test-results/
    │   └── .last-run.json
    └── tests/

## Project Overview
This document outlines the plan to migrate the existing React frontend to a modern stack using Vite, TypeScript, and Tailwind CSS. The migration will be done incrementally while maintaining feature parity with the current implementation.

## Current Tech Stack
- React 18
- Material UI (MUI)
- React Router DOM
- Axios
- React Markdown with Remark GFM
- Date-fns

## Target Tech Stack
- Vite 5.x
- React 18
- TypeScript 5.x
- Tailwind CSS 3.x
- Material UI (MUI) with Tailwind integration
- React Router DOM
- Axios
- React Markdown with Remark GFM
- Date-fns


## Best Practices for Building Vite Projects with React, TypeScript, and Tailwind CSS
- Use the official Vite React TypeScript template
- Keep dependencies minimal; install only needed libraries (React Router, etc.)
- Configure Tailwind in tailwind.config.js; purge unused styles
- Maintain a flat file structure under src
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
- Write concise, maintainable, and technically accurate TypeScript code with relevant examples.
- Use functional and declarative programming patterns; avoid classes.
- Favor iteration and modularization to adhere to DRY principles and avoid code duplication.
- Use descriptive variable names with auxiliary verbs (e.g., isLoading, hasError).
- Organize files systematically: each file should contain only related content, such as exported components, subcomponents, helpers, static content, and types.


**Learnings & Improvements:**
1. Testing:
   - Always check test coverage after implementing new components
   - Write tests alongside component development, not after
   - Use proper Suspense testing techniques
   - Use MSW's best practices for API mocking:
     - Keep handlers focused on happy paths
     - Use runtime overrides for specific test cases
     - Properly type request/response interfaces

2. TypeScript:
   - Define interfaces before implementing components
   - Use strict type checking from the start
   - Document complex type definitions
   - Configure module resolution properly:
     - Use "bundler" moduleResolution for Vite
     - Set up proper path aliases
     - Handle ESM imports correctly

3. Error Handling:
   - Implement error boundaries at appropriate component levels
   - Consider different types of errors (API, rendering, etc.)
   - Provide meaningful error messages to users
   - Use TypeScript to ensure error handling is comprehensive

4. Development Environment:
   - Properly configure VS Code settings for optimal development
   - Set up consistent formatting and linting rules
   - Handle file exclusions properly
   - Maintain separate tsconfig files for app and node environments