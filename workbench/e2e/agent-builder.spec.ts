import { test, expect, Page } from '@playwright/test';

test.describe('Agent Builder Feature', () => {
  test.beforeEach(async ({ page }) => {
    await page.goto('/');
    // Wait for the app to load
    await page.waitForSelector('.react-flow', { timeout: 10000 });
  });

  test.describe('Mode Toggle', () => {
    test('should display mode toggle with correct initial state', async ({ page }) => {
      const pipelineButton = page.locator('button:has-text("Pipeline Mode")');
      const agentButton = page.locator('button:has-text("Agent Mode")');

      await expect(pipelineButton).toBeVisible();
      await expect(agentButton).toBeVisible();

      // Pipeline mode should be active by default
      await expect(pipelineButton).toHaveClass(/active/);
      await expect(agentButton).not.toHaveClass(/active/);
    });

    test('should switch between Pipeline and Agent modes', async ({ page }) => {
      const agentButton = page.locator('button:has-text("Agent Mode")');
      const pipelineButton = page.locator('button:has-text("Pipeline Mode")');

      // Switch to Agent Mode
      await agentButton.click();
      await expect(agentButton).toHaveClass(/active/);
      await expect(pipelineButton).not.toHaveClass(/active/);

      // Verify Agent Builder toolbox appears
      await expect(page.locator('h2:has-text("Agent Builder")')).toBeVisible();

      // Switch back to Pipeline Mode
      await pipelineButton.click();
      await expect(pipelineButton).toHaveClass(/active/);
      await expect(agentButton).not.toHaveClass(/active/);

      // Verify Toolbox appears
      await expect(page.locator('h2:has-text("Toolbox")')).toBeVisible();
    });

    test('should preserve state when switching modes', async ({ page }) => {
      // Add a plugin node in pipeline mode
      const pluginCard = page.locator('.cursor-move').first();
      const canvas = page.locator('.react-flow__viewport');

      await pluginCard.dragTo(canvas, {
        targetPosition: { x: 300, y: 200 },
      });

      // Wait for node to be added
      await page.waitForSelector('.react-flow__node', { timeout: 5000 });
      const pipelineNodeCount = await page.locator('.react-flow__node').count();

      // Switch to Agent Mode
      await page.locator('button:has-text("Agent Mode")').click();

      // Switch back to Pipeline Mode
      await page.locator('button:has-text("Pipeline Mode")').click();

      // Verify pipeline nodes are preserved
      const nodesAfterSwitch = await page.locator('.react-flow__node').count();
      expect(nodesAfterSwitch).toBe(pipelineNodeCount);
    });
  });

  test.describe('Agent Creation', () => {
    test.beforeEach(async ({ page }) => {
      // Switch to Agent Mode
      await page.locator('button:has-text("Agent Mode")').click();
      await page.waitForSelector('h2:has-text("Agent Builder")');
    });

    test('should display "New Agent" card in Agent Mode', async ({ page }) => {
      const newAgentCard = page
        .locator('div:has-text("New Agent")')
        .filter({ hasText: 'Drag to canvas' });
      await expect(newAgentCard).toBeVisible();
      await expect(newAgentCard).toHaveClass(/cursor-move/);
    });

    test('should create agent node by dragging', async ({ page }) => {
      const newAgentCard = page
        .locator('div:has-text("New Agent")')
        .filter({ hasText: 'Drag to canvas' });
      const canvas = page.locator('.react-flow__viewport');

      await newAgentCard.dragTo(canvas, {
        targetPosition: { x: 400, y: 300 },
      });

      // Wait for agent node to appear
      await page.waitForSelector('[title*="Agent:"]', { timeout: 5000 });

      // Verify agent node has correct appearance
      const agentNode = page.locator('[title*="Agent:"]').first();
      await expect(agentNode).toBeVisible();
      await expect(agentNode).toContainText('🤖');
      await expect(agentNode).toContainText('New Agent');

      // Verify orange gradient background
      const nodeStyle = await agentNode.evaluate(el => window.getComputedStyle(el));
      expect(nodeStyle.background).toContain('orange');
    });

    test('should show gear icon on agent node', async ({ page }) => {
      await createAgentNode(page);

      const agentNode = page.locator('[title*="Agent:"]').first();
      const gearButton = agentNode.locator('button[aria-label="Configure agent"]');

      await expect(gearButton).toBeVisible();
      await expect(gearButton).toContainText('⚙️');
    });
  });

  test.describe('Agent Configuration Modal', () => {
    test.beforeEach(async ({ page }) => {
      await page.locator('button:has-text("Agent Mode")').click();
      await createAgentNode(page);
    });

    test('should open configuration modal on gear click', async ({ page }) => {
      const gearButton = page.locator('button[aria-label="Configure agent"]').first();
      await gearButton.click();

      // Wait for modal
      const modal = page.locator('h2:has-text("Configure Agent")').locator('..');
      await expect(modal).toBeVisible();

      // Verify modal sections
      await expect(modal.locator('h3:has-text("General Settings")')).toBeVisible();
      await expect(modal.locator('h3:has-text("Model Settings")')).toBeVisible();
      await expect(modal.locator('h3:has-text("System Prompt")')).toBeVisible();
      await expect(modal.locator('h3:has-text("Tools")')).toBeVisible();
    });

    test('should validate required fields', async ({ page }) => {
      const gearButton = page.locator('button[aria-label="Configure agent"]').first();
      await gearButton.click();

      // Clear name field
      const nameInput = page.locator('input#agentName');
      await nameInput.clear();

      // Try to save
      await page.locator('button:has-text("Save Configuration")').click();

      // Should show error
      await expect(page.locator('.bg-red-100:has-text("Agent name is required")')).toBeVisible();
    });

    test('should save agent configuration', async ({ page }) => {
      const gearButton = page.locator('button[aria-label="Configure agent"]').first();
      await gearButton.click();

      // Fill in configuration
      const nameInput = page.locator('input#agentName');
      await nameInput.clear();
      await nameInput.fill('Data Processing Agent');

      const promptTextarea = page.locator('textarea[placeholder*="You are a helpful assistant"]');
      await promptTextarea.clear();
      await promptTextarea.fill(
        'You are a data processing specialist. Help users analyze and transform their data efficiently.'
      );

      // Save
      await page.locator('button:has-text("Save Configuration")').click();

      // Modal should close
      await expect(page.locator('h2:has-text("Configure Agent")')).not.toBeVisible();

      // Agent node should update
      const agentNode = page.locator('[title*="Agent:"]').first();
      await expect(agentNode).toContainText('Data Processing Agent');
    });

    test('should add tools to agent', async ({ page }) => {
      const gearButton = page.locator('button[aria-label="Configure agent"]').first();
      await gearButton.click();

      // Click Add Tool button
      await page.locator('button:has-text("Add Tool")').click();

      // Tool selector should appear
      await expect(page.locator('h3:has-text("Select Tools to Add")')).toBeVisible();

      // Select a tool (assuming some tools exist)
      const firstTool = page.locator('.cursor-pointer').first();
      const toolName = await firstTool.locator('.font-medium').textContent();
      await firstTool.click();

      // Tool should be added to the list
      await expect(page.locator(`.bg-white:has-text("${toolName}")`)).toBeVisible();

      // Save configuration
      await page.locator('button:has-text("Save Configuration")').click();

      // Verify tool badge appears on node
      const agentNode = page.locator('[title*="Agent:"]').first();
      await expect(agentNode.locator('[title*="Tools:"]')).toBeVisible();
      await expect(agentNode.locator('[title*="Tools:"]')).toContainText('🔧');
    });
  });

  test.describe('Agent Edit Mode', () => {
    test.beforeEach(async ({ page }) => {
      await page.locator('button:has-text("Agent Mode")').click();
      await createAgentNode(page);
    });

    test('should open agent edit mode on double-click', async ({ page }) => {
      const agentNode = page.locator('[title*="Agent:"]').first();
      await agentNode.dblclick();

      // Wait for edit mode
      await expect(page.locator('h2:has-text("Agent Edit Mode")')).toBeVisible();
      await expect(page.locator('text=Configure agent handoffs and relationships')).toBeVisible();

      // Should show help panel
      await expect(page.locator('h4:has-text("Quick Help")')).toBeVisible();
    });

    test('should create handoff between agents', async ({ page }) => {
      // Create second agent
      await createAgentNode(page, { x: 600, y: 300 });

      // Open edit mode
      const firstAgent = page.locator('[title*="Agent:"]').first();
      await firstAgent.dblclick();

      // Wait for edit mode
      await page.waitForSelector('h2:has-text("Agent Edit Mode")');

      // Create connection by dragging from output to input handle
      const sourceHandle = page.locator('.react-flow__handle-right').first();
      const targetHandle = page.locator('.react-flow__handle-left').last();

      await sourceHandle.dragTo(targetHandle);

      // Handoff configuration modal should appear
      await expect(page.locator('h3:has-text("Configure Handoff")')).toBeVisible();

      // Enter handoff description
      const descInput = page.locator('input[placeholder="Enter handoff description..."]');
      await descInput.fill('Process complex data analysis tasks');

      // Create handoff
      await page.locator('button:has-text("Create Handoff")').click();

      // Verify edge is created
      await expect(page.locator('.react-flow__edge')).toBeVisible();

      // Close edit mode
      await page.locator('button:has-text("Close")').click();
    });
  });

  test.describe('Import/Export', () => {
    test('should export agent configuration', async ({ page }) => {
      await page.locator('button:has-text("Agent Mode")').click();
      await createAgentNode(page);

      // Configure the agent
      const gearButton = page.locator('button[aria-label="Configure agent"]').first();
      await gearButton.click();

      const nameInput = page.locator('input#agentName');
      await nameInput.clear();
      await nameInput.fill('Test Export Agent');

      await page.locator('button:has-text("Save Configuration")').click();

      // Export
      const downloadPromise = page.waitForEvent('download');
      await page.locator('button:has-text("Export YAML")').click();
      const download = await downloadPromise;

      // Verify filename
      expect(download.suggestedFilename()).toContain('agent');
      expect(download.suggestedFilename()).toMatch(/\.yaml$/);
    });

    test('should import agent configuration', async ({ page }) => {
      await page.locator('button:has-text("Agent Mode")').click();

      // Open import modal
      await page.locator('button:has-text("Import YAML")').click();

      // Verify modal title shows agent mode
      await expect(
        page.locator('h2:has-text("Import Agent Configuration from YAML")')
      ).toBeVisible();

      // Paste YAML content
      const yamlContent = `
default_agent_name: coordinator
history_storage: sqlite
agents:
  - name: coordinator
    prompt: You are a coordinator agent that delegates tasks.
    model: gpt-4
    model_settings:
      temperature: 0.7
      max_tokens: 2048
    handoff_names:
      - analyzer
  - name: analyzer
    prompt: You are a data analysis specialist.
    model: gpt-4
    model_settings:
      temperature: 0.5
      max_tokens: 2048
`;

      const textarea = page.locator('textarea#yaml-textarea');
      await textarea.fill(yamlContent);

      // Import
      await page.locator('button:has-text("Import Workflow")').click();

      // Verify agents are created
      await page.waitForSelector('[title*="Agent: coordinator"]', { timeout: 5000 });
      await expect(page.locator('[title*="Agent: coordinator"]')).toBeVisible();
      await expect(page.locator('[title*="Agent: analyzer"]')).toBeVisible();

      // Verify handoff edge exists
      await expect(page.locator('.react-flow__edge')).toBeVisible();
    });
  });

  test.describe('Visual Design and UX', () => {
    test.beforeEach(async ({ page }) => {
      await page.locator('button:has-text("Agent Mode")').click();
    });

    test('should show correct badge indicators', async ({ page }) => {
      await createAgentNode(page);
      const gearButton = page.locator('button[aria-label="Configure agent"]').first();
      await gearButton.click();

      // Add a tool
      await page.locator('button:has-text("Add Tool")').click();
      const firstTool = page.locator('.cursor-pointer').first();
      await firstTool.click();

      // Save
      await page.locator('button:has-text("Save Configuration")').click();

      // Verify tool badge
      const toolBadge = page.locator('[title*="Tools:"]').first();
      await expect(toolBadge).toBeVisible();
      await expect(toolBadge).toContainText('🔧');
      await expect(toolBadge).toHaveCSS('background-color', 'rgb(55, 65, 81)'); // gray-700
    });

    test('should show agent toolbox with correct content when agent selected', async ({ page }) => {
      await createAgentNode(page);

      // Select the agent
      const agentNode = page.locator('[title*="Agent:"]').first();
      await agentNode.click();

      // Toolbox should update
      await expect(page.locator('h2:has-text("Tools for:")')).toBeVisible();
      await expect(page.locator('.bg-orange-50:has-text("Selected Agent:")')).toBeVisible();
    });

    test('should have proper visual feedback for drag operations', async ({ page }) => {
      const newAgentCard = page
        .locator('div:has-text("New Agent")')
        .filter({ hasText: 'Drag to canvas' });

      // Hover should show shadow
      await newAgentCard.hover();
      await expect(newAgentCard).toHaveClass(/hover:shadow-lg/);

      // Verify orange gradient
      const bgStyle = await newAgentCard.evaluate(el => window.getComputedStyle(el).background);
      expect(bgStyle).toContain('orange');
    });
  });

  test.describe('Accessibility', () => {
    test('should have proper ARIA labels', async ({ page }) => {
      await page.locator('button:has-text("Agent Mode")').click();
      await createAgentNode(page);

      // Check gear button
      const gearButton = page.locator('button[aria-label="Configure agent"]').first();
      await expect(gearButton).toHaveAttribute('aria-label', 'Configure agent');

      // Check modal close button
      await gearButton.click();
      const closeButton = page.locator('button[aria-label="Close modal"]');
      await expect(closeButton).toBeVisible();
    });

    test('should be keyboard navigable', async ({ page }) => {
      await page.locator('button:has-text("Agent Mode")').click();

      // Tab to mode toggle
      await page.keyboard.press('Tab');
      await page.keyboard.press('Tab');

      // Should be able to switch modes with keyboard
      await page.keyboard.press('Enter');
      await expect(page.locator('button:has-text("Pipeline Mode")')).toHaveClass(/active/);
    });
  });
});

// Helper function to create an agent node
async function createAgentNode(page: Page, position = { x: 400, y: 300 }) {
  const newAgentCard = page
    .locator('div:has-text("New Agent")')
    .filter({ hasText: 'Drag to canvas' });
  const canvas = page.locator('.react-flow__viewport');

  await newAgentCard.dragTo(canvas, {
    targetPosition: position,
  });

  await page.waitForSelector('[title*="Agent:"]', { timeout: 5000 });
}
