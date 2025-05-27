// AgentEditMode component will be implemented here

import React, { useCallback, useState, useEffect } from 'react';
import ReactFlow, {
  Background,
  Controls,
  ReactFlowProvider,
  Connection,
  Edge,
  Node,
  ConnectionLineType,
  MiniMap,
  DefaultEdgeOptions,
  useReactFlow,
  Position,
  Handle,
} from 'reactflow';
import { Agent, AgentNodeData } from '../types/agent';
import { useWorkflowStore } from '../store/workflowStore';
import { AgentNode } from './AgentNode';

interface AgentEditModeProps {
  isOpen: boolean;
  onClose: () => void;
  initialAgentId?: string;
}

const nodeTypes = {
  agent: AgentNode,
};

const defaultEdgeOptions: DefaultEdgeOptions = {
  type: 'smoothstep',
  animated: true,
  style: {
    strokeWidth: 2,
    stroke: '#FF9800',
  },
  labelShowBg: true,
  labelBgPadding: [4, 2] as [number, number],
  labelBgBorderRadius: 4,
  labelBgStyle: { fill: 'rgba(255, 255, 255, 0.9)', fillOpacity: 0.9 },
  labelStyle: { fill: '#333', fontSize: 12, fontWeight: 500 },
};

function AgentEditModeContent({ isOpen, onClose, initialAgentId }: AgentEditModeProps) {
  const { fitView } = useReactFlow();
  const {
    agentNodes,
    agentEdges,
    onNodesChange,
    onEdgesChange,
    connectAgents,
    setSelectedNodeId,
    selectedAgentId,
    updateAgent,
    setAgentOverride,
  } = useWorkflowStore();

  const [handoffDescription, setHandoffDescription] = useState('');
  const [pendingConnection, setPendingConnection] = useState<Connection | null>(null);
  const [displayNodes, setDisplayNodes] = useState<Node<AgentNodeData>[]>([]);
  const [displayEdges, setDisplayEdges] = useState<Edge[]>([]);

  // Load the agent graph when opening with a specific agent
  useEffect(() => {
    if (isOpen && initialAgentId) {
      // Check if we're loading from URL (all agent nodes should be visible)
      const params = new URLSearchParams(window.location.search);
      const isFromUrl = params.get('agentId') === initialAgentId;

      if (isFromUrl) {
        // When loading from URL, show all agents
        setDisplayNodes(agentNodes);
        setDisplayEdges(agentEdges);

        // Select and focus on the initial agent
        setSelectedNodeId(initialAgentId);
        setTimeout(() => {
          if (agentNodes.length > 0) {
            // Focus on the selected agent but show all agents
            const selectedNode = agentNodes.find(n => n.id === initialAgentId);
            if (selectedNode) {
              fitView({
                nodes: [selectedNode],
                padding: 0.5,
                duration: 800,
              });
            } else {
              fitView({ padding: 0.2, duration: 800 });
            }
          }
        }, 100);
      } else {
        // Original behavior: show only connected agents when opened from UI
        // Find all agents connected to the initial agent
        const connectedAgentIds = new Set<string>();
        connectedAgentIds.add(initialAgentId);

        // Find all agents that this agent hands off to (children)
        const initialAgent = agentNodes.find(n => n.id === initialAgentId);
        if (initialAgent) {
          initialAgent.data.agent.handoffNames.forEach(handoffName => {
            const targetAgent = agentNodes.find(n => n.data.agent.name === handoffName);
            if (targetAgent) {
              connectedAgentIds.add(targetAgent.id);
            }
          });
        }

        // Find all agents that hand off to this agent (parents)
        agentNodes.forEach(node => {
          if (node.data.agent.handoffNames.includes(initialAgent?.data.agent.name || '')) {
            connectedAgentIds.add(node.id);
          }
        });

        // Recursively find all connected agents (siblings through shared parents/children)
        let previousSize = 0;
        while (connectedAgentIds.size !== previousSize) {
          previousSize = connectedAgentIds.size;
          const currentIds = Array.from(connectedAgentIds);

          currentIds.forEach(agentId => {
            const agent = agentNodes.find(n => n.id === agentId);
            if (agent) {
              // Add children
              agent.data.agent.handoffNames.forEach(handoffName => {
                const targetAgent = agentNodes.find(n => n.data.agent.name === handoffName);
                if (targetAgent) {
                  connectedAgentIds.add(targetAgent.id);
                }
              });

              // Add parents
              agentNodes.forEach(node => {
                if (node.data.agent.handoffNames.includes(agent.data.agent.name)) {
                  connectedAgentIds.add(node.id);
                }
              });
            }
          });
        }

        // Filter nodes and edges to only show connected agents
        const filteredNodes = agentNodes.filter(node => connectedAgentIds.has(node.id));
        const filteredEdges = agentEdges.filter(
          edge => connectedAgentIds.has(edge.source) && connectedAgentIds.has(edge.target)
        );

        setDisplayNodes(filteredNodes);
        setDisplayEdges(filteredEdges);

        // Select and focus on the initial agent
        setSelectedNodeId(initialAgentId);
        setTimeout(() => {
          if (filteredNodes.length > 0) {
            fitView({
              nodes: filteredNodes,
              padding: 0.2,
              duration: 800,
            });
          }
        }, 100);
      }
    } else if (isOpen && !initialAgentId) {
      // Show all agents if no specific agent is selected
      setDisplayNodes(agentNodes);
      setDisplayEdges(agentEdges);
      setTimeout(() => {
        fitView({ padding: 0.2, duration: 800 });
      }, 100);
    }
  }, [isOpen, initialAgentId, agentNodes, agentEdges, fitView, setSelectedNodeId]);

  // Add ESC key handler
  useEffect(() => {
    const handleEsc = (event: KeyboardEvent) => {
      if (event.key === 'Escape') {
        if (pendingConnection) {
          // Cancel pending connection first
          setPendingConnection(null);
          setHandoffDescription('');
        } else if (isOpen) {
          // Then close the modal
          onClose();
        }
      }
    };

    if (isOpen) {
      document.addEventListener('keydown', handleEsc);
      return () => {
        document.removeEventListener('keydown', handleEsc);
      };
    }
  }, [isOpen, onClose, pendingConnection]);

  const onConnect = useCallback((params: Connection) => {
    if (params.source && params.target) {
      setPendingConnection(params);
      setHandoffDescription('');
    }
  }, []);

  const handleCreateHandoff = useCallback(() => {
    if (pendingConnection && pendingConnection.source && pendingConnection.target) {
      const sourceAgent = agentNodes.find(n => n.id === pendingConnection.source)?.data.agent;
      const targetAgent = agentNodes.find(n => n.id === pendingConnection.target)?.data.agent;

      if (sourceAgent && targetAgent) {
        // Update source agent to include handoff
        const updatedHandoffs = [...sourceAgent.handoffNames];
        if (!updatedHandoffs.includes(targetAgent.name)) {
          updatedHandoffs.push(targetAgent.name);
          const updatedAgent = { ...sourceAgent, handoffNames: updatedHandoffs };
          updateAgent(sourceAgent.id, updatedAgent);
          // Mark this agent as overridden
          setAgentOverride(sourceAgent.id, updatedAgent);
        }

        // Create edge with description
        connectAgents(
          pendingConnection.source,
          pendingConnection.target,
          handoffDescription || `Handoff to ${targetAgent.name}`
        );
      }

      setPendingConnection(null);
      setHandoffDescription('');
    }
  }, [
    pendingConnection,
    handoffDescription,
    agentNodes,
    updateAgent,
    connectAgents,
    setAgentOverride,
  ]);

  const handleCancelHandoff = useCallback(() => {
    setPendingConnection(null);
    setHandoffDescription('');
  }, []);

  const isValidConnection = useCallback(
    (connection: Connection): boolean => {
      // Prevent self-connections
      if (connection.source === connection.target) return false;

      // Check if connection already exists
      const existingEdge = agentEdges.find(
        edge => edge.source === connection.source && edge.target === connection.target
      );

      return !existingEdge;
    },
    [agentEdges]
  );

  if (!isOpen) return null;

  return (
    <div className="fixed inset-0 z-50 bg-gray-900 bg-opacity-95">
      {/* Header */}
      <div className="absolute top-0 left-0 right-0 bg-gray-800 text-white p-4 flex items-center justify-between shadow-lg z-10">
        <div>
          <h2 className="text-xl font-bold">Agent Edit Mode</h2>
          <p className="text-sm text-gray-300 mt-1">Configure agent handoffs and relationships</p>
        </div>
        <button
          onClick={onClose}
          className="px-4 py-2 bg-gray-700 hover:bg-gray-600 rounded-md transition-colors flex items-center gap-2"
        >
          <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path
              strokeLinecap="round"
              strokeLinejoin="round"
              strokeWidth={2}
              d="M6 18L18 6M6 6l12 12"
            />
          </svg>
          Close
        </button>
      </div>

      {/* React Flow Canvas */}
      <div className="absolute inset-0 top-20">
        <ReactFlow
          nodes={displayNodes}
          edges={displayEdges}
          onNodesChange={onNodesChange}
          onEdgesChange={onEdgesChange}
          onConnect={onConnect}
          nodeTypes={nodeTypes}
          defaultEdgeOptions={defaultEdgeOptions}
          connectionLineType={ConnectionLineType.SmoothStep}
          isValidConnection={isValidConnection}
          fitView
          deleteKeyCode={['Backspace', 'Delete']}
          className="bg-gray-900"
        >
          <Background color="#374151" gap={16} />
          <Controls className="bg-gray-800 text-white" />
          <MiniMap nodeColor="#FF9800" className="bg-gray-800" maskColor="rgba(0, 0, 0, 0.8)" />
        </ReactFlow>
      </div>

      {/* Handoff Description Modal */}
      {pendingConnection && (
        <div className="absolute inset-0 flex items-center justify-center z-20 pointer-events-none">
          <div className="bg-white rounded-lg shadow-2xl p-6 max-w-md w-full pointer-events-auto">
            <h3 className="text-lg font-semibold mb-4">Configure Handoff</h3>
            <div className="mb-4">
              <label className="block text-sm font-medium text-gray-700 mb-2">
                Handoff Description
              </label>
              <input
                type="text"
                value={handoffDescription}
                onChange={e => setHandoffDescription(e.target.value)}
                placeholder="Enter handoff description..."
                className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-orange-500 focus:border-orange-500"
                autoFocus
              />
              <p className="mt-1 text-xs text-gray-500">
                Describe when and why this handoff should occur
              </p>
            </div>
            <div className="flex justify-end gap-3">
              <button
                onClick={handleCancelHandoff}
                className="px-4 py-2 text-gray-700 bg-gray-100 hover:bg-gray-200 rounded-md transition-colors"
              >
                Cancel
              </button>
              <button
                onClick={handleCreateHandoff}
                className="px-4 py-2 text-white bg-orange-600 hover:bg-orange-700 rounded-md transition-colors"
              >
                Create Handoff
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Help Panel */}
      <div className="absolute bottom-4 left-4 bg-gray-800 text-white p-4 rounded-lg shadow-lg max-w-sm">
        <h4 className="font-semibold mb-2">Quick Help</h4>
        <ul className="text-sm space-y-1 text-gray-300">
          <li>• Drag from agent output to input to create handoff</li>
          <li>• Click an agent to select it</li>
          <li>• Press Delete/Backspace to remove selected items</li>
          <li>• Use mouse wheel to zoom, drag to pan</li>
        </ul>
      </div>
    </div>
  );
}

export const AgentEditMode: React.FC<AgentEditModeProps> = props => {
  if (!props.isOpen) return null;

  return (
    <ReactFlowProvider>
      <AgentEditModeContent {...props} />
    </ReactFlowProvider>
  );
};
