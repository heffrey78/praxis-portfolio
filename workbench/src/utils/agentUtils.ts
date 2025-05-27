// Agent helper functions will be defined here

import { Agent } from '../types/agent';

/**
 * Extracts badge visibility status from agent configuration.
 * @param agent The agent configuration object.
 * @returns An object indicating which badges to show.
 */
export function extractBadges(agent: Agent | null | undefined): {
  tools: boolean;
  mcp: boolean;
  guardrails: boolean;
} {
  if (!agent) {
    return { tools: false, mcp: false, guardrails: false };
  }
  return {
    tools: !!(agent.availableTools && agent.availableTools.length > 0),
    mcp: !!(agent.mcpServers && agent.mcpServers.length > 0),
    // Assuming guardrails can be input or output, checking both if separate fields exist
    // For now, using a single `guardrails` field as per Agent type
    guardrails: !!(agent.guardrails && agent.guardrails.length > 0),
  };
}

// Add other agent-related utility functions here as needed.
