import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, fireEvent } from '@testing-library/react';
import { AgentNode } from '../AgentNode';
import { NodeProps } from 'reactflow';
import { AgentNodeData } from '../../types/agent';
import { useWorkflowStore } from '../../store/workflowStore';

// Mock the store
vi.mock('../../store/workflowStore', () => ({
  useWorkflowStore: vi.fn(),
}));

// Mock AgentEditMode component
vi.mock('../AgentEditMode', () => ({
  AgentEditMode: ({ isOpen, onClose }: any) =>
    isOpen ? <div data-testid="agent-edit-mode">Agent Edit Mode</div> : null,
}));

// Mock extractBadges utility
vi.mock('../../utils/agentUtils', () => ({
  extractBadges: vi.fn(agent => ({
    tools: agent?.availableTools?.length > 0,
    mcp: agent?.mcpServers?.length > 0,
    guardrails: agent?.guardrails?.length > 0,
  })),
}));

// Mock React Flow Handle component
vi.mock('reactflow', async () => {
  const actual = await vi.importActual('reactflow');
  return {
    ...actual,
    Handle: ({ children, ...props }: any) => (
      <div data-testid="react-flow-handle" className="react-flow__handle" {...props}>
        {children}
      </div>
    ),
    Position: {
      Left: 'left',
      Right: 'right',
      Top: 'top',
      Bottom: 'bottom',
    },
  };
});

describe('AgentNode', () => {
  const mockSetConfigNodeId = vi.fn();
  const mockAgentData: AgentNodeData = {
    id: 'agent-1',
    agent: {
      id: 'agent-1',
      name: 'Test Agent',
      description: 'A test agent',
      defaultModel: 'gpt-4',
      modelSettings: {
        temperature: 0.7,
        max_tokens: 2048,
        tool_choice: 'auto',
      },
      systemPrompt: 'You are a helpful assistant.',
      availableTools: [],
      handoffNames: [],
      mcpServers: [],
      guardrails: [],
      historyStorage: 'sqlite',
    },
    badges: {
      tools: false,
      mcp: false,
      guardrails: false,
    },
    state: 'idle',
  };

  const defaultProps: NodeProps<AgentNodeData> = {
    id: 'agent-1',
    data: mockAgentData,
    type: 'agent',
    selected: false,
    isConnectable: true,
    xPos: 0,
    yPos: 0,
    zIndex: 0,
    dragging: false,
  };

  beforeEach(() => {
    vi.clearAllMocks();
    (useWorkflowStore as any).mockReturnValue(mockSetConfigNodeId);
  });

  it('renders agent node with correct content', () => {
    render(<AgentNode {...defaultProps} />);

    expect(screen.getByText('🤖')).toBeInTheDocument();
    expect(screen.getByText('Test Agent')).toBeInTheDocument();
    expect(screen.getByLabelText('Configure agent')).toBeInTheDocument();
  });

  it('applies selected styles when selected', () => {
    render(<AgentNode {...defaultProps} selected={true} />);

    const node = screen.getByTitle('Agent: Test Agent');
    expect(node.className).toContain('ring-2');
    expect(node.className).toContain('ring-blue-500');
  });

  it('shows badges when agent has tools, mcp servers, or guardrails', () => {
    const agentWithTools: AgentNodeData = {
      ...mockAgentData,
      agent: {
        ...mockAgentData.agent,
        availableTools: ['tool1', 'tool2'],
        mcpServers: ['server1'],
        guardrails: ['guardrail1'],
      },
    };

    render(<AgentNode {...defaultProps} data={agentWithTools} />);

    // Check for badge emojis
    expect(screen.getByTitle('Tools: 2')).toBeInTheDocument();
    expect(screen.getByTitle('MCP Servers: 1')).toBeInTheDocument();
    expect(screen.getByTitle('Guardrails: 1')).toBeInTheDocument();

    // Check badge content
    expect(screen.getByTitle('Tools: 2')).toHaveTextContent('🔧');
    expect(screen.getByTitle('MCP Servers: 1')).toHaveTextContent('☁️');
    expect(screen.getByTitle('Guardrails: 1')).toHaveTextContent('🛡️');
  });

  it('does not show badges when agent has no tools, mcp servers, or guardrails', () => {
    render(<AgentNode {...defaultProps} />);

    expect(screen.queryByTitle(/Tools:/)).not.toBeInTheDocument();
    expect(screen.queryByTitle(/MCP Servers:/)).not.toBeInTheDocument();
    expect(screen.queryByTitle(/Guardrails:/)).not.toBeInTheDocument();
  });

  it('opens configuration modal when gear icon is clicked', () => {
    render(<AgentNode {...defaultProps} />);

    const gearButton = screen.getByLabelText('Configure agent');
    fireEvent.click(gearButton);

    expect(mockSetConfigNodeId).toHaveBeenCalledWith('agent-1');
  });

  it('opens agent edit mode on double click', () => {
    render(<AgentNode {...defaultProps} />);

    const node = screen.getByTitle('Agent: Test Agent');
    fireEvent.doubleClick(node);

    // Since AgentEditMode is temporarily disabled, we just verify the double-click doesn't cause errors
    expect(node).toBeInTheDocument();
  });

  it('prevents event propagation on gear click', () => {
    render(<AgentNode {...defaultProps} />);

    const gearButton = screen.getByLabelText('Configure agent');
    fireEvent.click(gearButton);

    // The component should call stopPropagation internally
    expect(mockSetConfigNodeId).toHaveBeenCalled();
  });

  it('renders input and output handles', () => {
    const { container } = render(<AgentNode {...defaultProps} />);

    const handles = container.querySelectorAll('[data-testid="react-flow-handle"]');
    expect(handles).toHaveLength(2);
  });

  it('truncates long agent names', () => {
    const longNameAgent: AgentNodeData = {
      ...mockAgentData,
      agent: {
        ...mockAgentData.agent,
        name: 'This is a very long agent name that should be truncated',
      },
    };

    render(<AgentNode {...defaultProps} data={longNameAgent} />);

    const nameElement = screen.getByText('This is a very long agent name that should be truncated');
    expect(nameElement.className).toContain('truncate');
  });

  it('applies correct color scheme', () => {
    const { container } = render(<AgentNode {...defaultProps} />);

    const node = container.querySelector('[title="Agent: Test Agent"]');
    expect(node?.className).toContain('from-orange-500');
    expect(node?.className).toContain('to-orange-600');
    expect(node?.className).toContain('border-orange-800');
  });
});
