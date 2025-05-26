# Testing Guide for Agent Builder Feature

## Overview

This guide covers testing strategies for the Agent Builder feature in the Workflow Workbench. We use a combination of unit tests (Vitest), integration tests, and end-to-end tests (Playwright) to ensure comprehensive coverage.

## Test Structure

```
src/
├── components/__tests__/      # Component unit tests
│   ├── AgentNode.test.tsx
│   ├── AgentConfigModal.test.tsx
│   └── AgentToolbox.test.tsx
├── utils/__tests__/           # Utility function tests
│   ├── agentUtils.test.ts
│   └── agentYamlParser.test.ts
└── store/__tests__/           # Store tests
    └── agentStore.test.ts

e2e/
├── agent-builder.spec.ts      # E2E tests for agent features
└── agent-integration.spec.ts  # Integration with pipeline mode
```

## Running Tests

### Unit Tests (Vitest)

```bash
# Run all unit tests
npm test

# Run tests in watch mode
npm test -- --watch

# Run tests with UI
npm run test:ui

# Run tests with coverage
npm test -- --coverage
```

### E2E Tests (Playwright)

```bash
# Run all E2E tests
npm run test:e2e

# Run E2E tests with UI mode
npm run test:e2e:ui

# Debug E2E tests
npm run test:e2e:debug

# Run specific test file
npx playwright test e2e/agent-builder.spec.ts

# Run tests in headed mode
npx playwright test --headed
```

## Testing Checklist

### UI/UX Critical Tests

#### Mode Toggle
- [x] Mode toggle is visible and accessible
- [x] Correct initial state (Pipeline Mode active)
- [x] Smooth transition between modes
- [x] State preservation when switching
- [x] Visual feedback for active mode

#### Agent Creation
- [x] "New Agent" card visibility in Agent Mode
- [x] Drag-and-drop functionality
- [x] Agent node appearance (orange gradient, robot icon)
- [x] Gear icon visibility and functionality
- [x] Badge indicators (tools, MCP, guardrails)

#### Agent Configuration
- [x] Modal opens on gear click
- [x] All configuration sections present
- [x] Form validation (required fields)
- [x] Tool selection interface
- [x] Save functionality
- [x] Modal close behavior

#### Agent Edit Mode
- [x] Opens on double-click
- [x] Multi-agent graph view
- [x] Handoff creation
- [x] Handoff description input
- [x] Help panel visibility
- [x] Close functionality

#### Import/Export
- [x] Export generates correct YAML
- [x] Import parses YAML correctly
- [x] Error handling for invalid YAML
- [x] Warning display for non-critical issues
- [x] Mode-aware import behavior

### Visual Design Tests

#### Colors and Styling
- [x] Orange gradient for agent nodes
- [x] Proper badge styling
- [x] Hover effects
- [x] Selected state styling
- [x] Modal styling consistency

#### Responsive Behavior
- [ ] Mobile viewport compatibility
- [ ] Zoom behavior
- [ ] Scroll handling in modals
- [ ] Touch interactions

### Accessibility Tests

- [x] ARIA labels on interactive elements
- [x] Keyboard navigation
- [ ] Screen reader compatibility
- [ ] Focus management
- [ ] Color contrast compliance

## Writing New Tests

### Unit Test Example

```typescript
import { describe, it, expect, vi } from 'vitest';
import { render, screen, fireEvent } from '@testing-library/react';
import { AgentNode } from '../AgentNode';

describe('AgentNode', () => {
  it('should open configuration on gear click', () => {
    const mockSetConfigNodeId = vi.fn();
    
    render(<AgentNode {...props} />);
    
    const gearButton = screen.getByLabelText('Configure agent');
    fireEvent.click(gearButton);
    
    expect(mockSetConfigNodeId).toHaveBeenCalledWith('agent-1');
  });
});
```

### E2E Test Example

```typescript
import { test, expect } from '@playwright/test';

test('should create agent by dragging', async ({ page }) => {
  await page.goto('/');
  await page.locator('button:has-text("Agent Mode")').click();
  
  const newAgentCard = page.locator('div:has-text("New Agent")');
  const canvas = page.locator('.react-flow__viewport');
  
  await newAgentCard.dragTo(canvas);
  
  await expect(page.locator('[title*="Agent:"]')).toBeVisible();
});
```

## Test Data

### Sample Agent YAML

```yaml
default_agent_name: coordinator
history_storage: sqlite
agents:
  - name: coordinator
    prompt: You are a coordinator agent that delegates tasks.
    model: gpt-4
    model_settings:
      temperature: 0.7
      max_tokens: 2048
    tools:
      - data_processor
      - text_analyzer
    handoff_names:
      - specialist
  - name: specialist
    prompt: You are a specialist agent for complex tasks.
    model: gpt-4
    model_settings:
      temperature: 0.5
      max_tokens: 2048
```

## Debugging Tests

### Vitest Debugging

1. Use `test.only()` to run a single test
2. Add `console.log()` statements
3. Use VS Code debugger with breakpoints
4. Check test output with `--reporter=verbose`

### Playwright Debugging

1. Use `--debug` flag for step-by-step debugging
2. Use `page.pause()` to pause execution
3. Use `--headed` to see browser
4. Save screenshots on failure:
   ```typescript
   await page.screenshot({ path: 'debug.png' });
   ```
5. Use trace viewer for detailed debugging:
   ```bash
   npx playwright show-trace trace.zip
   ```

## Performance Testing

### Metrics to Monitor

1. **Mode Switch Time**: Should be < 100ms
2. **Agent Creation Time**: Should be < 200ms
3. **Configuration Save Time**: Should be < 500ms
4. **Import/Export Time**: Should scale linearly with agent count

### Performance Test Example

```typescript
test('mode switch performance', async ({ page }) => {
  const startTime = Date.now();
  
  await page.locator('button:has-text("Agent Mode")').click();
  await page.waitForSelector('h2:has-text("Agent Builder")');
  
  const switchTime = Date.now() - startTime;
  expect(switchTime).toBeLessThan(100);
});
```

## Continuous Integration

### GitHub Actions Configuration

```yaml
name: Tests
on: [push, pull_request]

jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v3
      - uses: actions/setup-node@v3
        with:
          node-version: 18
      - run: npm ci
      - run: npm run test:run
      - run: npx playwright install --with-deps
      - run: npm run test:e2e
```

## Common Issues and Solutions

### Issue: Tests fail due to timing
**Solution**: Use proper wait conditions
```typescript
// Bad
await page.wait(1000);

// Good
await page.waitForSelector('[title*="Agent:"]');
```

### Issue: Flaky drag-and-drop tests
**Solution**: Use precise coordinates and wait for animations
```typescript
await newAgentCard.dragTo(canvas, {
  targetPosition: { x: 400, y: 300 },
  force: true
});
```

### Issue: Modal tests fail
**Solution**: Ensure modal is fully rendered
```typescript
await page.waitForSelector('.modal-class', { state: 'visible' });
```

## Test Coverage Goals

- **Unit Tests**: 80% coverage minimum
- **Integration Tests**: All critical user flows
- **E2E Tests**: Happy paths and error scenarios
- **Visual Regression**: Key UI states

Run coverage report:
```bash
npm test -- --coverage
```

## Resources

- [Vitest Documentation](https://vitest.dev/)
- [Playwright Documentation](https://playwright.dev/)
- [Testing Library](https://testing-library.com/)
- [React Testing Best Practices](https://kentcdodds.com/blog/common-mistakes-with-react-testing-library) 