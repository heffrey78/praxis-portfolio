import React, { Suspense } from 'react';
import { Link, Outlet } from 'react-router-dom';
import { ErrorBoundary } from './components/ErrorBoundary';
import { LoadingSpinner } from './components/LoadingSpinner';

interface AppProps {
  children?: React.ReactNode;
}

const App = ({ children }: AppProps) => {
  return (
    <div className="min-h-screen bg-gray-50" data-testid="app-container">
      <header className="bg-blue-600 text-white shadow">
        <div className="container mx-auto px-4">
          <div className="flex items-center justify-between h-16">
            <h1 className="text-xl font-semibold">
              AudioVideo Compression Toolkit Summarizer
            </h1>
            <nav className="flex space-x-4" aria-label="Main navigation">
              <Link
                to="/"
                className="px-3 py-2 rounded-md hover:bg-blue-700 transition-colors"
                data-discover="true"
                aria-label="Go to home page"
              >
                Summarize
              </Link>
              <Link
                to="/history"
                className="px-3 py-2 rounded-md hover:bg-blue-700 transition-colors"
                data-discover="true"
                aria-label="Go to history page"
              >
                History
              </Link>
            </nav>
          </div>
        </div>
      </header>
      <main 
        className="container mx-auto px-4 py-8" 
        aria-label="Main content"
        aria-live="polite"
      >
        <ErrorBoundary>
          <Suspense
            fallback={
              <div className="h-[calc(100vh-64px)]">
                <LoadingSpinner aria-label="Loading page content" />
              </div>
            }
          >
            {children || <Outlet />}
          </Suspense>
        </ErrorBoundary>
      </main>
    </div>
  );
};

export default App;
