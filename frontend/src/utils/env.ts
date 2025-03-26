export function getApiUrl(): string {
  return import.meta.env.VITE_API_URL || 'http://localhost:8080';
}

export function getApiKey(): string {
  // Get the API key from environment variable or use fallback for development
  const apiKey = import.meta.env.VITE_API_KEY || 'random-api-key-for-testing';
  
  // Log a warning if we're using the fallback key in development mode
  if (process.env.NODE_ENV === 'development' && apiKey === 'random-api-key-for-testing') {
    console.warn('Using fallback API key. Set VITE_API_KEY in your .env file for proper authentication.');
  }
  
  return apiKey;
} 