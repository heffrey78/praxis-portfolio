import React from 'react';
import ReactDOM from 'react-dom/client';
import { RouterProvider } from 'react-router-dom';
import { ApolloProvider } from '@apollo/client';
import { router } from './routes';
import { client } from './apollo/client';
import { ErrorBoundary } from "./components/ErrorBoundary";
import "./index.css";

async function enableMocking() {
  console.log("=== Checking MSW Initialization ===");
  console.log("NODE_ENV:", process.env.NODE_ENV);
  console.log("VITE_NODE_ENV:", import.meta.env.MODE);

  if (process.env.NODE_ENV === "test") {
    console.log("=== Starting MSW Worker ===");
    const { worker } = await import("./mocks/browser");
    const result = await worker.start();
    console.log("=== MSW Worker Started ===", result);
    return result;
  }

  console.log("=== Skipping MSW Worker (production) ===");
  return Promise.resolve();
}

// Create a wrapper component to avoid hooks initialization issues
const AppWithProviders = () => {
  return (
    <React.StrictMode>
      <ErrorBoundary>
        <ApolloProvider client={client}>
          <RouterProvider router={router} />
        </ApolloProvider>
      </ErrorBoundary>
    </React.StrictMode>
  );
};

enableMocking().then(() => {
  console.log("=== MSW Initialization Complete ===");
  const rootElement = document.getElementById("root");
  if (!rootElement) throw new Error("Root element not found");

  ReactDOM.createRoot(rootElement).render(<AppWithProviders />);
});
