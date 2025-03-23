# Mock Service Worker (MSW) Configuration Guide

## Overview
This project uses Mock Service Worker (MSW) to intercept and mock network requests in different environments:
- Development: Optional mocking via environment variable
- E2E Tests: Node-based mocking
- Unit Tests: Node-based mocking

## Configuration

### Development Environment
To enable/disable MSW in development:

1. Set `VITE_ENABLE_MSW` in `.env.development`:
```ini
VITE_ENABLE_MSW=true  # Enable MSW
VITE_ENABLE_MSW=false # Disable MSW (use real API)
```

2. Set API URL in `.env.development`:
```ini
VITE_API_URL=http://localhost:8080
```

### Adding New Mock Handlers

Add new handlers in `src/mocks/handlers.ts`:

```typescript
export const handlers = [
  http.get(`${API_URL}/api/your-endpoint`, () => {
    return HttpResponse.json({
      // Your mock response
    })
  }),
]
```

### Debug Logging

To enable debug logging in tests:

```typescript
page.on('console', msg => console.log('Browser console:', msg.type(), msg.text()))
page.on('request', req => console.log('Request:', req.method(), req.url()))
page.on('response', res => console.log('Response:', res.status(), res.url()))
```

## Environment-Specific Behavior

### Development
- MSW only runs if `VITE_ENABLE_MSW=true`
- Unhandled requests show warnings by default
- Browser-based service worker handles requests

### E2E Tests (Playwright)
- Always uses MSW in Node mode
- Unhandled requests bypass to network
- No browser service worker needed

### Unit Tests (Vitest)
- Always uses MSW in Node mode
- Unhandled requests bypass to network
- Handlers reset between tests

## Troubleshooting

1. **Double Mocking**: If you see multiple interceptions, check:
   - MSW is not running in both browser and Node
   - Environment variables are correctly set
   - Test setup is using shared server configuration

2. **Missing Mocks**: If requests aren't being mocked:
   - Verify handler URL matches exactly
   - Check API_URL configuration
   - Ensure MSW is enabled in your environment

3. **CORS Issues**: Add proper CORS headers in handlers:
```typescript
return new HttpResponse(data, {
  headers: {
    'Access-Control-Allow-Origin': '*',
    'Access-Control-Allow-Methods': 'GET, POST, OPTIONS',
    'Access-Control-Allow-Headers': '*'
  }
})
``` 