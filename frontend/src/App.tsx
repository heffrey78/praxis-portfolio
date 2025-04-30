import React, { Suspense } from 'react';
import { Link, Outlet } from 'react-router-dom';
import { ErrorBoundary } from './components/ErrorBoundary';
import { LoadingSpinner } from './components/LoadingSpinner';
import { ThemeToggle } from './components/layout/ThemeToggle';
import { ThemeProvider } from './context/ThemeContext';

interface AppProps {
  children?: React.ReactNode;
}

const App = ({ children }: AppProps) => {
  return (
    <ThemeProvider>
      <div
        className="min-h-screen bg-gray-50 dark:bg-gray-900 dark:text-gray-100 transition-colors duration-200"
        data-testid="app-container"
      >
        <header className="bg-blue-600 dark:bg-blue-800 text-white shadow">
          <div className="container mx-auto px-4 md:px-6 lg:px-8 xl:px-10">
            <div className="flex items-center justify-between h-16">
              <Link
                to="/"
                className="px-3 py-2 rounded-md hover:bg-blue-700 dark:hover:bg-blue-700 transition-colors"
                data-discover="true"
                aria-label="Go to home page"
              >
                <h1 className="text-xl font-semibold">Praxis</h1>
              </Link>
              <nav
                className="flex items-center space-x-4"
                aria-label="Main navigation"
              >
                <Link
                  to="/history"
                  className="px-3 py-2 rounded-md hover:bg-blue-700 dark:hover:bg-blue-700 transition-colors"
                  data-discover="true"
                  aria-label="Go to history page"
                >
                  History
                </Link>
                <div className="w-10 flex items-center justify-center">
                  <ThemeToggle className="text-white bg-blue-500 dark:bg-blue-700 hover:bg-blue-400 dark:hover:bg-blue-600 transition-colors" />
                </div>
              </nav>
            </div>
          </div>
        </header>
        <main
          className="container mx-auto px-4 md:px-6 lg:px-8 xl:px-10 py-8 w-full max-w-4xl md:max-w-5xl lg:max-w-6xl xl:max-w-7xl 2xl:max-w-[90rem]"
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
    </ThemeProvider>
  );
};

export default App;
