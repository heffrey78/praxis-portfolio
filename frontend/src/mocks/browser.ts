import { setupWorker } from 'msw/browser'
import { handlers } from './handlers'

// Prevent browser worker initialization in test environment
if (typeof process !== 'undefined' && process.env.NODE_ENV !== 'test') {
  throw new Error('Browser MSW worker should only be imported in test environment');
}

export const worker = setupWorker(...handlers) 
