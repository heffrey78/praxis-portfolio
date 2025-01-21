import type { Page } from '@playwright/test';

export const enableDebugLogging = (page: Page) => {
  // Log console messages
  page.on('console', msg => {
    console.log(`Browser ${msg.type()}: ${msg.text()}`);
  });

  // Log all requests
  page.on('request', request => {
    console.log(`Request: ${request.method()} ${request.url()}`);
    const data = request.postData();
    if (data) {
      console.log('Request Data:', data);
    }
  });

  // Log all responses
  page.on('response', response => {
    console.log(`Response: ${response.status()} ${response.url()}`);
    response.text().then(body => {
      if (body) {
        try {
          const json = JSON.parse(body);
          console.log('Response Data:', json);
        } catch {
          console.log('Response Text:', body.substring(0, 1000));
        }
      }
    }).catch(() => {});
  });

  // Log all errors
  page.on('pageerror', error => {
    console.error('Page Error:', error);
  });

  // Log all console errors
  page.on('console', msg => {
    if (msg.type() === 'error') {
      console.error('Console Error:', msg.text());
    }
  });
}; 