import { setupWorker } from 'msw/browser'
import { handlers } from './handlers'

console.log('=== MSW Browser Setup ===')
console.log('NODE_ENV:', process.env.NODE_ENV)
console.log('VITE_NODE_ENV:', import.meta.env.MODE)

// Allow MSW in development and test
if (process.env.NODE_ENV === 'production') {
  console.log('=== MSW Browser Setup: Skipping in production ===')
  throw new Error('Browser MSW worker should not be used in production');
}

console.log('=== MSW Browser Setup: Creating Worker ===')
export const worker = setupWorker(...handlers) 
