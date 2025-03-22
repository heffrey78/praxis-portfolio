import React from 'react';
import ReactDOM from 'react-dom/client';
import { RouterProvider } from 'react-router-dom';
import { ApolloProvider } from '@apollo/client';
import { router } from './routes';
import { client } from './apollo/client';
import './index.css';

async function enableMocking() {
  console.log('=== Checking MSW Initialization ===')
  console.log('NODE_ENV:', process.env.NODE_ENV)
  console.log('VITE_NODE_ENV:', import.meta.env.MODE)
  
  if (process.env.NODE_ENV === 'test') {
    console.log('=== Starting MSW Worker ===')
    const { worker } = await import('./mocks/browser')
    const result = await worker.start()
    console.log('=== MSW Worker Started ===', result)
    return result
  }

  console.log('=== Skipping MSW Worker (production) ===')
  return Promise.resolve()
}

enableMocking().then(() => {
  console.log('=== MSW Initialization Complete ===')
  ReactDOM.createRoot(document.getElementById('root')!).render(
    <React.StrictMode>
      <ApolloProvider client={client}>
        <RouterProvider router={router} />
      </ApolloProvider>
    </React.StrictMode>,
  );
});
