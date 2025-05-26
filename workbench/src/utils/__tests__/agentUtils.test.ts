import { describe, it, expect } from 'vitest';
import { extractBadges } from '../agentUtils';
import { Agent } from '../../types/agent';

describe('agentUtils', () => {
  describe('extractBadges', () => {
    const baseAgent: Agent = {
      id: 'test-agent',
      name: 'Test Agent',
      description: 'Test description',
      defaultModel: 'gpt-4',
      modelSettings: {
        temperature: 0.7,
        max_tokens: 2048,
      },
      systemPrompt: 'You are a test agent.',
      availableTools: [],
      handoffNames: [],
      mcpServers: [],
      guardrails: [],
      historyStorage: 'sqlite',
    };

    it('returns all false for agent with no tools, mcp servers, or guardrails', () => {
      const badges = extractBadges(baseAgent);

      expect(badges).toEqual({
        tools: false,
        mcp: false,
        guardrails: false,
      });
    });

    it('returns tools: true when agent has tools', () => {
      const agentWithTools: Agent = {
        ...baseAgent,
        availableTools: ['tool1', 'tool2'],
      };

      const badges = extractBadges(agentWithTools);
      expect(badges.tools).toBe(true);
      expect(badges.mcp).toBe(false);
      expect(badges.guardrails).toBe(false);
    });

    it('returns mcp: true when agent has MCP servers', () => {
      const agentWithMCP: Agent = {
        ...baseAgent,
        mcpServers: ['server1', 'server2', 'server3'],
      };

      const badges = extractBadges(agentWithMCP);
      expect(badges.tools).toBe(false);
      expect(badges.mcp).toBe(true);
      expect(badges.guardrails).toBe(false);
    });

    it('returns guardrails: true when agent has guardrails', () => {
      const agentWithGuardrails: Agent = {
        ...baseAgent,
        guardrails: ['guardrail1'],
      };

      const badges = extractBadges(agentWithGuardrails);
      expect(badges.tools).toBe(false);
      expect(badges.mcp).toBe(false);
      expect(badges.guardrails).toBe(true);
    });

    it('returns all true when agent has all features', () => {
      const fullyConfiguredAgent: Agent = {
        ...baseAgent,
        availableTools: ['tool1', 'tool2'],
        mcpServers: ['server1'],
        guardrails: ['guardrail1', 'guardrail2'],
      };

      const badges = extractBadges(fullyConfiguredAgent);
      expect(badges).toEqual({
        tools: true,
        mcp: true,
        guardrails: true,
      });
    });

    it('handles null agent gracefully', () => {
      const badges = extractBadges(null);

      expect(badges).toEqual({
        tools: false,
        mcp: false,
        guardrails: false,
      });
    });

    it('handles undefined agent gracefully', () => {
      const badges = extractBadges(undefined);

      expect(badges).toEqual({
        tools: false,
        mcp: false,
        guardrails: false,
      });
    });

    it('handles empty arrays correctly', () => {
      const agentWithEmptyArrays: Agent = {
        ...baseAgent,
        availableTools: [],
        mcpServers: [],
        guardrails: [],
      };

      const badges = extractBadges(agentWithEmptyArrays);
      expect(badges).toEqual({
        tools: false,
        mcp: false,
        guardrails: false,
      });
    });

    it('handles missing array properties gracefully', () => {
      const partialAgent = {
        ...baseAgent,
        availableTools: undefined,
        mcpServers: null,
        guardrails: undefined,
      } as any;

      const badges = extractBadges(partialAgent);
      expect(badges).toEqual({
        tools: false,
        mcp: false,
        guardrails: false,
      });
    });
  });
});
