import type { Page } from '@playwright/test';
import { StatusArtifact } from "../hooks/usePipelineStatus";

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

/**
 * Log artifact status changes to console in a formatted way
 */
export function logArtifactStatus(artifact: StatusArtifact, prevStatus?: string): void {
  // Skip logging if in production
  if (process.env.NODE_ENV === 'production') return;
  
  const statusEmoji = {
    pending: '⏳',
    running: '🔄',
    completed: '✅',
    failed: '❌',
  }[artifact.status] || '❓';
  
  const statusChange = prevStatus 
    ? `${prevStatus} → ${artifact.status}`
    : artifact.status;
  
  const sizeInfo = artifact.info?.size 
    ? `(${formatFileSize(artifact.info.size)})`
    : '';
  
  console.log(
    `${statusEmoji} Artifact [${artifact.stepName}]: ${artifact.name} ${sizeInfo} - ${statusChange}`
  );
}

/**
 * Format file size in human-readable format
 */
export function formatFileSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  if (bytes < 1024 * 1024 * 1024) return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
  return `${(bytes / (1024 * 1024 * 1024)).toFixed(1)} GB`;
}

/**
 * Log a summary of all artifacts
 */
export function logArtifactSummary(artifacts: StatusArtifact[]): void {
  if (process.env.NODE_ENV === 'production') return;
  
  const total = artifacts.length;
  const completed = artifacts.filter(a => a.status === 'completed').length;
  const running = artifacts.filter(a => a.status === 'running').length;
  const pending = artifacts.filter(a => a.status === 'pending').length;
  const failed = artifacts.filter(a => a.status === 'failed').length;
  
  console.log('=== Artifact Status Summary ===');
  console.log(`Total: ${total} | ✅ Completed: ${completed} | 🔄 Running: ${running} | ⏳ Pending: ${pending} | ❌ Failed: ${failed}`);
  console.log('=============================');
} 