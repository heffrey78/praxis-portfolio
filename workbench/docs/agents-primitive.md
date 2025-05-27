# Agent Builder Feature - Product Requirements Document

## Executive Summary

This PRD defines the implementation of an "Agent Builder" mode for the Workflow Workbench, enabling users to create, configure, and orchestrate AI agents using the OpenAI Agents framework. The feature introduces a new primitive type "Agent" alongside the existing "Pipeline" primitive, with a dedicated mode for building multi-agent systems.

## Table of Contents

1. [Overview](#overview)
2. [User Stories](#user-stories)
3. [Functional Requirements](#functional-requirements)
4. [UI/UX Specification](#uiux-specification)
5. [Technical Requirements](#technical-requirements)
6. [Data Models](#data-models)
7. [Implementation Phases](#implementation-phases)
8. [Future Enhancements](#future-enhancements)

---

## Overview

### Background

The backend now supports a new "Agent" primitive powered by the OpenAI Agents framework. Agents are LLMs equipped with instructions, tools, and handoffs to other agents. This feature enables users to build sophisticated multi-agent systems where agents can delegate tasks to each other and use plugins/pipelines as tools.

### Goals

- Enable visual construction of multi-agent systems
- Seamless integration with existing pipeline functionality
- Intuitive UI/UX for agent configuration and orchestration
- Support for agent handoffs and tool management
- Import/export capabilities for agent configurations

### Non-Goals (Phase 1)

- Nested agent structures (agents within agents)
- Real-time agent conversation simulation
- Model compatibility validation
- MCP server status monitoring
- Template library for common agent patterns

---

## User Stories

### Core User Journeys

1. **Pipeline User Discovers Agents**
   - As a pipeline user, I want to drag an agent node onto my pipeline canvas
   - Double-clicking the agent node should open the agent configuration interface
   - I can configure the agent to use my existing plugins as tools

2. **Direct Agent Builder Access**
   - As a user, I want to toggle to "Agent Mode" to build multi-agent systems
   - The mode switch should be clearly visible and well-labeled
   - My pipeline work should be preserved when switching modes

3. **Agent Configuration**
   - As a user, I want to configure agent properties (name, model, system prompt)
   - I want to add plugins and pipelines as tools for my agents
   - I want to define handoffs between agents with descriptions

4. **Multi-Agent Orchestration**
   - As a user, I want to visually connect agents to define handoff relationships
   - I want to see handoff descriptions on the connections
   - I want to support circular handoffs (A→B→C→A)

5. **Import/Export**
   - As a user, I want to export my agent configuration as YAML
   - I want to import existing agent configurations
   - System prompts should be included inline in the export

---

## Functional Requirements

### Mode Switching

1. **Toggle Control**
   - Prominent toggle button for switching between "Pipeline Mode" and "Agent Mode"
   - Located in high visual priority area (e.g., top toolbar)
   - Clear labeling: "Pipeline Mode" ↔ "Agent Mode"

2. **State Preservation**
   - Pipeline state must be preserved when switching to Agent Mode
   - Agent configuration must be preserved when switching back
   - Both modes share the same canvas but maintain separate node collections

### Agent Nodes

1. **Visual Distinction**
   - Agent nodes must be visually distinct from plugin nodes
   - Follow existing node design patterns from `PluginNode.tsx`
   - Color scheme: Orange gradient (#FF9800 to #F57C00) - consistent with UI spec interaction nodes
   - Icon: Robot emoji (🤖) for clear agent identification

2. **Node Information Display**
   - Subtle badges showing:
     - Number of tools attached
     - Number of handoffs configured
     - Model type (abbreviated)
   - Double-click opens agent edit mode
   - Gear icon opens configuration modal

### Agent Configuration

1. **Configuration Modal (Gear Icon)**
   - **Global Settings**
     - Agent name
     - Model selection (dropdown)
     - Model settings (temperature, max_tokens, etc.)
     - History storage type (sqlite/file)
   
   - **System Prompt**
     - Large text area for inline prompt editing
     - Syntax highlighting for better readability
     - Character/token count indicator
   
   - **MCP Servers**
     - Select list showing available MCP servers
     - Add/remove functionality
     - Display server configuration details
   
   - **Tools Section**
     - Drag-and-drop area for adding plugins/pipelines
     - List of currently attached tools
     - Tool configuration on hover/expand
     - Filter to exclude flow control plugins

2. **Agent Edit Mode (Double-click)**
   - Opens dedicated view for multi-agent graph editing
   - Shows all agents in the configuration
   - Allows editing connections between agents
   - Each agent can be selected and configured

### Tool Management

1. **Adding Tools**
   - Drag plugins from toolbox to agent's tool section
   - Pipelines can also be used as tools
   - Automatic filtering of incompatible plugins (flow control)

2. **Tool Configuration**
   - Hover over tool to see configuration options
   - Expandable panel for detailed configuration
   - Same configuration interface as regular plugin nodes

3. **Visual Indicators**
   - Badge on agent node showing tool count
   - Tool list in configuration modal
   - Clear indication of tool types (plugin vs pipeline)

### Handoff Management

1. **Creating Handoffs**
   - Connect agents by dragging from output to input handles
   - Handoff description appears on edge label
   - Support for multiple handoffs per agent

2. **Handoff Visualization**
   - Edges styled similar to pipeline connections
   - Handoff description visible on hover or as label
   - Different edge color/style to distinguish from pipeline edges

3. **Circular Handoffs**
   - Full support for circular handoff patterns
   - Visual indication of circular relationships
   - No restrictions on handoff topology

### Toolbox Behavior

1. **Agent Mode Toolbox**
   - When no agent selected: Only "New Agent" option available
   - When agent selected: Shows available plugins/pipelines for tools
   - Clear visual separation between agents and tools
   - Search/filter functionality maintained

2. **Plugin Filtering**
   - Exclude flow control plugins (loop, conditional)
   - Show compatible plugins based on agent context
   - Group by plugin type for easier navigation

### Import/Export

1. **Export Format**
   - Standard YAML format matching backend structure
   - Inline system prompts (no external files in Phase 1)
   - Complete agent configuration including all agents

2. **Import Functionality**
   - Full configuration import only (no partial imports)
   - Validation of YAML structure
   - Error handling for invalid configurations

---

## UI/UX Specification

### Visual Design System

#### Agent Node Design - "Robot Badge" Concept

The agent node follows a distinctive "Robot Badge" design that clearly differentiates it from pipeline plugins while providing rich visual feedback about the agent's configuration state.

**Base Structure:**
```
     🔧 ☁️ 🛡️  ← Status badges (conditional)
   ┌─────────────────────┐
○──│  🤖 Agent Name      │──○  ← Input/Output handles
   │                     │
   │     ⚙️              │  ← Gear icon (always present)
   └─────────────────────┘
```

**Visual Specifications:**

1. **Shape & Layout**
   - Rounded rectangle with pill-like appearance
   - Orange gradient background (#FF9800 to #F57C00)
   - Dark brown border (#8D4E00) for definition
   - Robot icon (🤖) on the left side
   - Agent name in bold white text

2. **Status Badges (Top Row)**
   - **🔧 Wrench**: Tools configured (`tools` array populated)
   - **☁️ Cloud**: MCP servers connected (`mcp_server_names` populated)
   - **🛡️ Shield**: Guardrails active (`output_guardrails` or `input_guardrails` populated)
   - Badges appear only when relevant features are configured
   - Semi-transparent white background with dark icons

3. **Control Elements**
   - **⚙️ Gear Icon**: Always present, bottom-right corner
   - Click opens agent configuration modal
   - Hover effect for interactivity indication

4. **Connection Ports**
   - **Left Handle (○)**: Input port for receiving data/context
   - **Right Handle (○)**: Output port for results/handoffs
   - Standard circular handles matching pipeline node style
   - No "Terminate" port in Phase 1 (simplified design)

**State Variations:**

1. **Base State (Gear Only)**
   ```
   ┌─────────────────────┐
○──│  🤖 New Agent       │──○
   │                     │
   │     ⚙️              │
   └─────────────────────┘
   ```

2. **Tools Configured**
   ```
        🔧
   ┌─────────────────────┐
○──│  🤖 Data Agent      │──○
   │                     │
   │     ⚙️              │
   └─────────────────────┘
   ```

3. **Fully Configured**
   ```
     🔧 ☁️ 🛡️
   ┌─────────────────────┐
○──│  🤖 Smart Agent     │──○
   │                     │
   │     ⚙️              │
   └─────────────────────┘
   ```

**Colors & Styling:**
- **Background**: Orange gradient (#FF9800 to #F57C00)
- **Border**: Dark brown (#8D4E00, 2px)
- **Text**: White (#FFFFFF) for contrast
- **Robot Icon**: Dark brown (#8D4E00)
- **Badges**: White background (rgba(255,255,255,0.9)) with dark icons
- **Gear Icon**: Dark brown (#8D4E00) with hover state

**Badge Meanings:**

| Badge | Icon | Meaning | YAML Field |
|-------|------|---------|------------|
| Tools | 🔧 | At least one tool bound to the agent | `tools: []` |
| MCP | ☁️ | Connected to MCP servers | `mcp_server_names: []` |
| Guardrails | 🛡️ | Input/output guardrails active | `output_guardrails: []` |
| Config | ⚙️ | Click to edit (always present) | - |

**Interaction Behaviors:**
- **Single Click**: Select node (standard React Flow behavior)
- **Double Click**: Open agent edit mode (multi-agent graph view)
- **Gear Click**: Open configuration modal
- **Badge Hover**: Show tooltip with details
- **Drag**: Move node (standard React Flow behavior)

#### Mode Toggle Design

```
┌─────────────────────────────────┐
│ Pipeline Mode │ Agent Mode      │ ← Toggle switch
└─────────────────────────────────┘
```

**Placement:** Top toolbar, prominent position
**Style:** Modern toggle with clear active state

#### Agent Configuration Modal

```
┌─────────────────────────────────────────┐
│ Configure Agent: [Agent Name]           │
├─────────────────────────────────────────┤
│ General Settings                        │
│ ├─ Name: [_______________]              │
│ ├─ Model: [gpt-4 ▼]                    │
│ └─ Settings: [Configure...]             │
│                                         │
│ System Prompt                           │
│ ┌─────────────────────────────────────┐ │
│ │ You are a helpful assistant...      │ │
│ │                                     │ │
│ └─────────────────────────────────────┘ │
│                                         │
│ Tools (3)                    [+ Add]    │
│ ├─ 🔧 Plugin: Data Processor           │
│ ├─ 🔧 Plugin: Text Analyzer            │
│ └─ 📊 Pipeline: Analysis Flow          │
│                                         │
│ MCP Servers                             │
│ └─ [Select server... ▼]                │
│                                         │
│ Handoffs                                │
│ └─ Configure in Agent Edit Mode         │
└─────────────────────────────────────────┘
```

### Interaction Patterns

1. **Drag and Drop**
   - Smooth drag preview
   - Valid drop zones highlighted
   - Clear visual feedback for invalid drops

2. **Connection Creation**
   - Similar to pipeline connections
   - Handoff description input on creation
   - Validation for circular references allowed

3. **Mode Switching**
   - Instant switch with state preservation
   - Visual transition to indicate mode change
   - Clear indication of current mode

---

## Technical Requirements

### Frontend Architecture

1. **New Components**
   - `AgentNode.tsx` - Agent node component (follows `PluginNode.tsx` patterns)
   - `AgentConfigModal.tsx` - Configuration interface (extends `ConfigurationModal.tsx` patterns)
   - `AgentEditMode.tsx` - Multi-agent graph editor
   - `AgentToolbox.tsx` - Modified toolbox (extends `PluginPanel.tsx` patterns)

2. **State Management**
   - Extend `workflowStore` to handle agent state
   - Separate state branches for pipeline and agent modes
   - Persistent storage for both modes

 3. **Type Definitions**
    ```typescript
    interface Agent {
      id: string;
      name: string;
      description: string;
      defaultModel: string;
      modelSettings: Record<string, any>;
      systemPrompt: string;
      availableTools: string[];
      handoffNames: string[];
      mcpServers: string[];
      guardrails: string[];
      historyStorage: 'sqlite' | 'file';
    }

    interface AgentConfig {
      default_agent_name: string;
      history_storage: string;
      mcp_servers: Record<string, any>;
      agents: Agent[];
    }

    interface AgentNodeData {
      id: string;
      yamlPath: string;
      badges: {
        tools: boolean;
        mcp: boolean;
        guardrails: boolean;
      };
      state: 'idle' | 'running' | 'error';
      agent: Agent;
    }
    ```

4. **Badge Resolution Logic**
   ```typescript
   function extractBadges(agent: Agent): { tools: boolean; mcp: boolean; guardrails: boolean } {
     return {
       tools: Boolean(agent.availableTools?.length),
       mcp: Boolean(agent.mcpServers?.length),
       guardrails: Boolean(agent.guardrails?.length),
     };
   }
   ```

### Integration Points

1. **GraphQL Queries**
   - Reuse existing `agents` query
   - Add mutations for agent CRUD operations
   - Handle real-time updates

2. **Plugin System**
   - Extend plugin fetcher to identify agent-compatible plugins
   - Filter flow control plugins
   - Support pipeline-as-tool configuration

3. **Import/Export**
   - YAML parser for agent configurations
   - Validation against schema
   - Error handling and user feedback

### Performance Considerations

1. **Rendering**
   - Optimize agent node rendering
   - Lazy load agent configurations
   - Efficient state updates

2. **Auto-layout**
   - Implement force-directed layout for agent graphs
   - Cached layout calculations
   - Smooth transitions

---

## Data Models

### Agent Configuration Schema

```yaml
default_agent_name: string
history_storage: sqlite | file
mcp_servers: 
  server_name:
    type: string
    url: string
    config: object
agents:
  - name: string
    prompt: string  # Inline system prompt
    handoff_description: string
    model: string
    model_settings:
      tool_choice: auto | required | none
      temperature: number
      max_tokens: number
    tools: string[]  # Plugin/pipeline IDs
    mcp_server_names: string[]
    handoff_names: string[]  # Other agent names
    output_guardrails: string[]
```

### Storage Structure

```typescript
interface WorkflowState {
  // Existing pipeline state
  pipelineNodes: Node[];
  pipelineEdges: Edge[];
  
  // New agent state
  agentMode: boolean;
  agentNodes: AgentNode[];
  agentEdges: AgentEdge[];
  agentConfig: AgentConfig;
  selectedAgentId: string | null;
}
```

---

## Implementation Checklist

### Agent Node Component Implementation

1. **React Component Structure**
   ```typescript
   // AgentNode.tsx
   interface AgentNodeProps {
     data: AgentNodeData;
     selected: boolean;
   }

   const AgentNode: React.FC<AgentNodeProps> = ({ data, selected }) => {
     const badges = extractBadges(data.agent);
     
     return (
       <div className="agent-node">
         {/* Status badges */}
         <div className="badges-row">
           {badges.tools && <Badge icon="🔧" tooltip="Tools configured" />}
           {badges.mcp && <Badge icon="☁️" tooltip="MCP servers connected" />}
           {badges.guardrails && <Badge icon="🛡️" tooltip="Guardrails active" />}
         </div>
         
         {/* Main node body */}
         <div className="node-body">
           <Handle type="target" position={Position.Left} />
           <div className="node-content">
             <span className="robot-icon">🤖</span>
             <span className="agent-name">{data.agent.name}</span>
             <button 
               className="gear-button"
               onClick={() => openConfigModal(data.agent.id)}
             >
               ⚙️
             </button>
           </div>
           <Handle type="source" position={Position.Right} />
         </div>
       </div>
     );
   };
   ```

2. **CSS Styling (Tailwind)**
   ```css
   .agent-node {
     @apply relative bg-gradient-to-r from-orange-500 to-orange-600;
     @apply border-2 border-orange-800 rounded-lg;
     @apply text-white font-bold;
     @apply min-w-48 min-h-16;
   }

   .badges-row {
     @apply absolute -top-6 left-1/2 transform -translate-x-1/2;
     @apply flex gap-1;
   }

   .badge {
     @apply bg-white bg-opacity-90 rounded-full w-6 h-6;
     @apply flex items-center justify-center text-sm;
   }

   .node-body {
     @apply relative p-3 flex items-center justify-between;
   }

   .gear-button {
     @apply absolute bottom-1 right-1 w-6 h-6;
     @apply hover:bg-orange-700 rounded transition-colors;
   }
   ```

3. **Badge Component**
   ```typescript
   interface BadgeProps {
     icon: string;
     tooltip: string;
   }

   const Badge: React.FC<BadgeProps> = ({ icon, tooltip }) => (
     <div className="badge" title={tooltip}>
       {icon}
     </div>
   );
   ```

4. **Graph Validation**
   ```typescript
   function validateAgentGraph(agents: Agent[]): ValidationResult {
     const errors: string[] = [];
     const warnings: string[] = [];

     agents.forEach(agent => {
       // Check handoff references
       agent.handoffNames.forEach(handoffName => {
         if (!agents.find(a => a.name === handoffName)) {
           errors.push(`Agent "${agent.name}" references unknown handoff "${handoffName}"`);
         }
       });

       // Check for isolated agents
       const hasIncomingHandoffs = agents.some(a => 
         a.handoffNames.includes(agent.name)
       );
       if (!hasIncomingHandoffs && agent.name !== 'default_agent_name') {
         warnings.push(`Agent "${agent.name}" has no incoming handoffs`);
       }
     });

     return { errors, warnings, isValid: errors.length === 0 };
   }
   ```

### Integration Tasks

1. **Extend Workflow Store**
   - Add agent mode state
   - Implement agent CRUD operations
   - Handle mode switching with state preservation

2. **Update Toolbox Component**
   - Show agents when in agent mode
   - Filter plugins based on selected agent
   - Add "New Agent" option

3. **Create Agent Configuration Modal**
   - Form fields for all agent properties
   - Tool management interface
   - MCP server selection
   - System prompt editor

4. **Implement Import/Export**
   - YAML parser for agent configurations
   - Export current agent setup
   - Validation and error handling

### Step-by-Step Implementation Guide

#### Step 1: Setup and Project Structure
1. **Create new files in the existing structure:**
   ```
   src/
   ├── components/
   │   ├── AgentNode.tsx          # New
   │   ├── AgentConfigModal.tsx   # New
   │   ├── AgentEditMode.tsx      # New
   │   └── AgentToolbox.tsx       # New
   ├── types/
   │   └── agent.ts               # New - Agent-specific types
   ├── utils/
   │   ├── agentUtils.ts          # New - Agent helper functions
   │   └── agentYamlParser.ts     # New - YAML import/export
   └── store/
       └── agentStore.ts          # New - Agent state management
   ```

2. **Install additional dependencies (if needed):**
   ```bash
   npm install js-yaml @types/js-yaml
   ```

#### Step 2: Extend Existing Store
1. **Modify `src/store/workflowStore.ts`:**
   ```typescript
   // Add to existing WorkflowState interface
   interface WorkflowState {
     // ... existing fields
     
     // Agent-specific state
     agentMode: boolean;
     agentNodes: Node<AgentNodeData>[];
     agentEdges: Edge[];
     agentConfig: AgentConfig | null;
     selectedAgentId: string | null;
     
     // Agent actions
     setAgentMode: (mode: boolean) => void;
     addAgent: (agent: Agent, position: { x: number; y: number }) => void;
     updateAgent: (agentId: string, updates: Partial<Agent>) => void;
     removeAgent: (agentId: string) => void;
     connectAgents: (sourceId: string, targetId: string, handoffDescription: string) => void;
     importAgentConfig: (config: AgentConfig) => void;
     exportAgentConfig: () => string;
   }
   ```

#### Step 3: Create Agent Types
1. **Create `src/types/agent.ts`:**
   ```typescript
   export interface Agent {
     id: string;
     name: string;
     description: string;
     defaultModel: string;
     modelSettings: {
       tool_choice?: 'auto' | 'required' | 'none';
       temperature?: number;
       max_tokens?: number;
       [key: string]: any;
     };
     systemPrompt: string;
     availableTools: string[];
     handoffNames: string[];
     mcpServers: string[];
     guardrails: string[];
     historyStorage: 'sqlite' | 'file';
   }

   export interface AgentConfig {
     default_agent_name: string;
     history_storage: 'sqlite' | 'file';
     mcp_servers: Record<string, {
       type: string;
       url: string;
       config: Record<string, any>;
     }>;
     agents: Agent[];
   }

   export interface AgentNodeData {
     id: string;
     agent: Agent;
     badges: {
       tools: boolean;
       mcp: boolean;
       guardrails: boolean;
     };
     state: 'idle' | 'running' | 'error';
   }
   ```

#### Step 4: Implement Mode Toggle
1. **Modify `src/App.tsx` to add mode toggle:**
   ```typescript
   // Add to existing App component
   const { agentMode, setAgentMode } = useWorkflowStore();
   
   // Add toggle component in the toolbar
   <div className="mode-toggle">
     <button
       className={`toggle-btn ${!agentMode ? 'active' : ''}`}
       onClick={() => setAgentMode(false)}
     >
       Pipeline Mode
     </button>
     <button
       className={`toggle-btn ${agentMode ? 'active' : ''}`}
       onClick={() => setAgentMode(true)}
     >
       Agent Mode
     </button>
   </div>
   ```

#### Step 5: Create Agent Node Component
1. **Implement `src/components/AgentNode.tsx` (following `PluginNode.tsx` patterns):**
   ```typescript
   import React, { memo, useCallback } from 'react';
   import { Handle, Position } from 'reactflow';
   import { useWorkflowStore } from '../store/workflowStore';
   import { AgentNodeData } from '../types/agent';
   import { extractBadges } from '../utils/agentUtils';

   interface AgentNodeProps {
     data: AgentNodeData;
     id: string;
     selected?: boolean;
   }

   export const AgentNode = memo(({ data, id, selected = false }: AgentNodeProps) => {
     const setConfigNodeId = useWorkflowStore(state => state.setConfigNodeId);
     const badges = extractBadges(data.agent);
     
     const handleConfigClick = useCallback((event: React.MouseEvent) => {
       event.stopPropagation(); // Prevent node selection
       setConfigNodeId(id);
     }, [id, setConfigNodeId]);

     // Follow existing PluginNode styling patterns
     const containerClasses = `
       flex flex-col shadow-md border rounded-lg
       min-w-48 min-h-16 transition-all duration-150
       bg-gradient-to-r from-orange-500 to-orange-600
       border-orange-800 text-white
       ${selected ? 'ring-2 ring-blue-500' : ''}
     `;

     return (
       <div className={containerClasses}>
         {/* Status badges - positioned above node */}
         <div className="absolute -top-6 left-1/2 transform -translate-x-1/2 flex gap-1">
           {badges.tools && (
             <div className="badge bg-white bg-opacity-90 rounded-full w-6 h-6 flex items-center justify-center text-sm" title="Tools configured">
               🔧
             </div>
           )}
           {badges.mcp && (
             <div className="badge bg-white bg-opacity-90 rounded-full w-6 h-6 flex items-center justify-center text-sm" title="MCP servers connected">
               ☁️
             </div>
           )}
           {badges.guardrails && (
             <div className="badge bg-white bg-opacity-90 rounded-full w-6 h-6 flex items-center justify-center text-sm" title="Guardrails active">
               🛡️
             </div>
           )}
         </div>
         
         {/* Header - following PluginNode pattern */}
         <div className="relative pl-4 pr-3 py-2">
           <div className="flex items-center justify-between w-full">
             <div className="flex items-center gap-3 pr-10">
               <span className="text-2xl">🤖</span>
               <span className="text-xs font-semibold truncate max-w-[140px]" title={data.agent.name}>
                 {data.agent.name}
               </span>
             </div>
             <div className="flex items-center gap-2">
               <span className="text-[10px] px-1.5 py-0.5 rounded bg-white bg-opacity-20">
                 Agent
               </span>
               <button
                 onClick={handleConfigClick}
                 className="w-6 h-6 flex items-center justify-center rounded-full transition-colors text-white hover:bg-white hover:bg-opacity-20"
                 aria-label="Configure agent"
                 title="Configure agent"
               >
                 <svg xmlns="http://www.w3.org/2000/svg" className="h-4 w-4" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                   <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M10.325 4.317c.426-1.756 2.924-1.756 3.35 0a1.724 1.724 0 002.573 1.066c1.543-.94 3.31.826 2.37 2.37a1.724 1.724 0 001.065 2.572c1.756.426 1.756 2.924 0 3.35a1.724 1.724 0 00-1.066 2.573c.94 1.543-.826 3.31-2.37 2.37a1.724 1.724 0 00-2.572 1.065c-.426 1.756-2.924 1.756-3.35 0a1.724 1.724 0 00-2.573-1.066c-1.543.94-3.31-.826-2.37-2.37a1.724 1.724 0 00-1.065-2.572c-1.756-.426-1.756-2.924 0-3.35a1.724 1.724 0 001.066-2.573c-.94-1.543.826-3.31 2.37-2.37.996.608 2.296.07 2.572-1.065z" />
                   <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M15 12a3 3 0 11-6 0 3 3 0 016 0z" />
                 </svg>
               </button>
             </div>
           </div>
         </div>

         {/* Connection Points - simplified for agents */}
         <div className="px-4 py-3 flex justify-between">
           <div className="relative">
             <Handle
               type="target"
               position={Position.Left}
               className="w-3 h-3 !rounded-full"
               style={{ backgroundColor: 'white', border: '2px solid #FF9800', left: -8 }}
             />
             <span className="text-[10px] text-orange-100 pl-2">Input</span>
           </div>
           <div className="relative">
             <span className="text-[10px] text-orange-100 pr-2">Output</span>
             <Handle
               type="source"
               position={Position.Right}
               className="w-3 h-3 !rounded-full"
               style={{ backgroundColor: '#FF9800', border: '2px solid white', right: -22 }}
             />
           </div>
         </div>
       </div>
     );
   });
   ```

#### Step 6: Implement Configuration Modal
1. **Create `src/components/AgentConfigModal.tsx` (extending `ConfigurationModal.tsx` patterns):**
   ```typescript
   import React, { useState, useEffect } from 'react';
   import { Agent } from '../types/agent';

   interface AgentConfigModalProps {
     isOpen: boolean;
     onClose: () => void;
     agent: Agent | null;
     onSave: (agentId: string, agentData: Agent) => void;
     nodeId: string | null;
   }

   export const AgentConfigModal: React.FC<AgentConfigModalProps> = ({
     isOpen,
     onClose,
     agent,
     onSave,
     nodeId,
   }) => {
     const [formData, setFormData] = useState<Agent | null>(null);
     const [error, setError] = useState<string | null>(null);

     // Initialize form values when agent changes (following ConfigurationModal pattern)
     useEffect(() => {
       if (agent) {
         setFormData({ ...agent });
       }
     }, [agent]);

     if (!isOpen || !agent || !nodeId || !formData) return null;

     const handleSave = () => {
       // Validate required fields
       if (!formData.name.trim()) {
         setError('Agent name is required');
         return;
       }
       if (!formData.systemPrompt.trim()) {
         setError('System prompt is required');
         return;
       }

       onSave(nodeId, formData);
       onClose();
     };

     const handleInputChange = (field: keyof Agent, value: any) => {
       setFormData(prev => prev ? { ...prev, [field]: value } : null);
       setError(null);
     };

     return (
       <div className="fixed inset-0 z-50 flex items-center justify-center bg-black bg-opacity-50 backdrop-blur-sm">
         <div className="bg-white rounded-lg shadow-xl p-6 w-full max-w-2xl relative max-h-[90vh] overflow-hidden">
           <button
             onClick={onClose}
             className="absolute top-3 right-3 text-gray-500 hover:text-gray-800 text-2xl"
             aria-label="Close modal"
           >
             &times;
           </button>
           <h2 className="text-xl font-semibold mb-4 text-gray-800">Configure Agent: {agent.name}</h2>

           {error && (
             <div className="bg-red-100 border border-red-400 text-red-700 px-4 py-3 rounded relative mb-4" role="alert">
               <strong className="font-bold">Error:</strong>
               <span className="block sm:inline ml-2">{error}</span>
             </div>
           )}

           <div className="overflow-y-auto max-h-[60vh] space-y-4">
             {/* General Settings */}
             <section>
               <h3 className="text-lg font-medium text-gray-900 mb-3">General Settings</h3>
               <div className="space-y-4">
                 <div>
                   <label className="block text-sm font-medium text-gray-700 mb-1">
                     Name <span className="text-red-500">*</span>
                   </label>
                   <input
                     type="text"
                     value={formData.name}
                     onChange={(e) => handleInputChange('name', e.target.value)}
                     className="block w-full px-3 py-2 border border-gray-300 rounded-md shadow-sm focus:outline-none focus:ring-indigo-500 focus:border-indigo-500 sm:text-sm"
                   />
                 </div>
                 <div>
                   <label className="block text-sm font-medium text-gray-700 mb-1">Model</label>
                   <select
                     value={formData.defaultModel}
                     onChange={(e) => handleInputChange('defaultModel', e.target.value)}
                     className="block w-full px-3 py-2 border border-gray-300 rounded-md shadow-sm focus:outline-none focus:ring-indigo-500 focus:border-indigo-500 sm:text-sm"
                   >
                     <option value="gpt-4">GPT-4</option>
                     <option value="gpt-3.5-turbo">GPT-3.5 Turbo</option>
                     <option value="claude-3">Claude 3</option>
                   </select>
                 </div>
               </div>
             </section>

             {/* System Prompt */}
             <section>
               <h3 className="text-lg font-medium text-gray-900 mb-3">System Prompt</h3>
               <textarea
                 value={formData.systemPrompt}
                 onChange={(e) => handleInputChange('systemPrompt', e.target.value)}
                 placeholder="You are a helpful assistant..."
                 rows={8}
                 className="block w-full px-3 py-2 border border-gray-300 rounded-md shadow-sm focus:outline-none focus:ring-indigo-500 focus:border-indigo-500 sm:text-sm font-mono"
               />
               <div className="mt-1 text-xs text-gray-500">
                 {formData.systemPrompt.length} characters
               </div>
             </section>

             {/* Tools Section */}
             <section>
               <h3 className="text-lg font-medium text-gray-900 mb-3">
                 Tools ({formData.availableTools.length})
               </h3>
               <div className="space-y-2 mb-4">
                 {formData.availableTools.map((tool, index) => (
                   <div key={index} className="flex items-center justify-between p-2 bg-gray-50 rounded">
                     <span className="flex items-center gap-2">
                       🔧 <span className="text-sm">{tool}</span>
                     </span>
                     <button 
                       onClick={() => {
                         const newTools = formData.availableTools.filter((_, i) => i !== index);
                         handleInputChange('availableTools', newTools);
                       }}
                       className="text-red-600 hover:text-red-800 text-sm"
                     >
                       Remove
                     </button>
                   </div>
                 ))}
               </div>
               <button className="px-4 py-2 bg-blue-500 text-white rounded hover:bg-blue-600 text-sm">
                 + Add Tool
               </button>
             </section>
           </div>
           
           <div className="mt-6 flex justify-end space-x-3 border-t pt-4">
             <button
               type="button"
               onClick={onClose}
               className="px-4 py-2 text-sm font-medium text-gray-700 bg-white border border-gray-300 rounded-md shadow-sm hover:bg-gray-50 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-indigo-500"
             >
               Cancel
             </button>
             <button
               type="button"
               onClick={handleSave}
               className="inline-flex justify-center px-4 py-2 text-sm font-medium text-white bg-indigo-600 border border-transparent rounded-md shadow-sm hover:bg-indigo-700 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-indigo-500"
             >
               Save Configuration
             </button>
           </div>
         </div>
       </div>
     );
   };
   ```

#### Step 7: Add CSS Styles (Minimal - Leveraging Existing Tailwind)
1. **Add minimal agent-specific styles to `src/index.css` (most styling is inline Tailwind):**
   ```css
   /* Agent-specific styles - minimal additions to existing CSS */
   
   /* Mode Toggle Styles */
   .mode-toggle {
     @apply flex bg-gray-200 rounded-lg p-1;
   }

   .toggle-btn {
     @apply px-4 py-2 rounded-md transition-all duration-200;
     @apply text-sm font-medium;
   }

   .toggle-btn.active {
     @apply bg-white shadow-sm text-blue-600;
   }

   .toggle-btn:not(.active) {
     @apply text-gray-600 hover:text-gray-800;
   }
   
   /* Note: Agent node styles are handled inline with Tailwind classes
      following the existing PluginNode.tsx pattern. Modal styles reuse
      existing ConfigurationModal.tsx patterns. */
   ```

#### Step 8: Integration Points
1. **Update `src/App.tsx` to register agent node type:**
   ```typescript
   import { AgentNode } from './components/AgentNode';

   const nodeTypes = {
     plugin: PluginNode,
     agent: AgentNode,  // Add this line
   };
   ```

2. **Update toolbox to show agents in agent mode**
3. **Implement YAML import/export functionality**
4. **Add GraphQL integration for agent CRUD operations**

#### Step 9: Testing Checklist
- [ ] Mode toggle switches correctly
- [ ] Agent nodes render with correct badges
- [ ] Configuration modal opens and saves changes
- [ ] Agents can be connected with handoffs
- [ ] Import/export works with valid YAML
- [ ] State persists when switching modes
- [ ] Error handling for invalid configurations

---

## Implementation Phases

### Phase 1: Core Functionality (MVP)
1. Mode toggle implementation
2. Basic agent node visualization
3. Agent configuration modal
4. Simple handoff connections
5. Basic import/export

### Phase 2: Enhanced Features
1. Agent edit mode (multi-agent graph)
2. Tool configuration interface
3. Auto-layout for agent graphs
4. Handoff descriptions on edges
5. Improved visual design

### Phase 3: Advanced Capabilities
1. Pipeline-as-tool support
2. MCP server management
3. Advanced tool configuration
4. Circular handoff visualization
5. Performance optimizations

---

## Adherence to Existing Patterns

### Following Established Conventions

This PRD ensures consistency with the existing codebase by:

1. **Component Structure**
   - `AgentNode.tsx` follows the exact same patterns as `PluginNode.tsx`
   - Uses `memo()`, `useCallback()`, and same prop structure
   - Reuses existing styling classes and layout patterns
   - Maintains consistent handle positioning and styling

2. **Modal Implementation**
   - `AgentConfigModal.tsx` extends `ConfigurationModal.tsx` patterns
   - Same prop interface structure (`isOpen`, `onClose`, `onSave`, `nodeId`)
   - Identical error handling and validation patterns
   - Reuses existing Tailwind classes and modal styling

3. **State Management**
   - Extends existing `workflowStore.ts` rather than creating separate store
   - Follows same naming conventions (`setConfigNodeId`, `onNodesChange`)
   - Maintains existing localStorage persistence patterns
   - Uses same state update patterns and action signatures

4. **Toolbox Integration**
   - `AgentToolbox.tsx` extends `PluginPanel.tsx` patterns
   - Reuses existing search, filter, and categorization logic
   - Maintains same drag-and-drop implementation
   - Follows existing loading and error state patterns

5. **Visual Design Consistency**
   - Agent nodes use orange color scheme matching UI spec interaction nodes
   - Follows existing node shape and sizing conventions
   - Reuses existing badge and icon patterns
   - Maintains consistent spacing and typography

6. **Type Safety**
   - Extends existing type definitions rather than duplicating
   - Follows same interface naming conventions
   - Maintains compatibility with existing React Flow types
   - Uses consistent optional/required field patterns

### Avoiding Redundancy

- **No duplicate CSS**: Leverages existing Tailwind classes
- **No duplicate logic**: Reuses existing utility functions
- **No duplicate patterns**: Extends rather than recreates components
- **No duplicate state**: Integrates with existing store structure

### Best Practices Followed

- **DRY Principle**: Reuses existing code patterns and utilities
- **Consistent Naming**: Follows established naming conventions
- **Type Safety**: Maintains strict TypeScript interfaces
- **Performance**: Uses React.memo and useCallback appropriately
- **Accessibility**: Maintains existing ARIA labels and keyboard navigation
- **Error Handling**: Follows established error boundary patterns

---

## Common Pitfalls and Solutions

### For Junior Developers

1. **State Management Confusion**
   - **Problem**: Mixing pipeline and agent state
   - **Solution**: Keep separate state branches and use clear naming conventions
   - **Example**: Use `agentNodes` vs `pipelineNodes`, not just `nodes`

2. **React Flow Integration Issues**
   - **Problem**: Agent nodes not rendering correctly
   - **Solution**: Ensure agent node type is registered in `nodeTypes` object
   - **Check**: Verify `data` prop structure matches `AgentNodeData` interface

3. **Badge Logic Errors**
   - **Problem**: Badges showing incorrectly
   - **Solution**: Use the `extractBadges` utility function consistently
   - **Debug**: Log agent data to verify array lengths

4. **Modal State Management**
   - **Problem**: Modal not closing or saving properly
   - **Solution**: Use controlled components with proper state lifting
   - **Pattern**: Parent component manages modal open/close state

5. **CSS Styling Issues**
   - **Problem**: Tailwind classes not applying
   - **Solution**: Ensure Tailwind is configured for new file paths
   - **Check**: Verify `tailwind.config.js` includes agent component paths

### Debugging Tips

1. **Use React DevTools** to inspect component state and props
2. **Console.log agent data** to verify structure matches interfaces
3. **Check browser network tab** for GraphQL query/mutation errors
4. **Use TypeScript errors** as guidance for interface mismatches
5. **Test mode switching** frequently during development

### Performance Considerations

1. **Memoize expensive calculations** like badge extraction
2. **Use React.memo** for agent nodes to prevent unnecessary re-renders
3. **Debounce search/filter** in toolbox for better UX
4. **Lazy load** agent configurations to improve initial load time

---

## API Integration Guide

### GraphQL Queries and Mutations

1. **Fetch Agents**
   ```typescript
   const GET_AGENTS = gql`
     query GetAgents {
       agents {
    id
    name
    description
    defaultModel
    modelSettings
    availableTools
    guardrails
    mcpServers
    handoffNames
    supportsStreaming
    historyStorage
    systemPrompt
    promptFilename
  }
}
   `;
   ```

2. **Create Agent**
   ```typescript
   const CREATE_AGENT = gql`
     mutation CreateAgent($input: AgentInput!) {
       createAgent(input: $input) {
         id
         name
         # ... other fields
       }
     }
   `;
   ```

3. **Update Agent**
   ```typescript
   const UPDATE_AGENT = gql`
     mutation UpdateAgent($id: ID!, $input: AgentInput!) {
       updateAgent(id: $id, input: $input) {
         id
         name
         # ... other fields
       }
     }
   `;
   ```

### Error Handling Patterns

1. **GraphQL Errors**
   ```typescript
   try {
     const result = await createAgent({ variables: { input: agentData } });
   } catch (error) {
     if (error.graphQLErrors?.length > 0) {
       // Handle GraphQL errors
       console.error('GraphQL Error:', error.graphQLErrors[0].message);
     } else if (error.networkError) {
       // Handle network errors
       console.error('Network Error:', error.networkError);
     }
   }
   ```

2. **Validation Errors**
   ```typescript
   const validateAgent = (agent: Agent): string[] => {
     const errors: string[] = [];
     
     if (!agent.name.trim()) {
       errors.push('Agent name is required');
     }
     
     if (!agent.systemPrompt.trim()) {
       errors.push('System prompt is required');
     }
     
     if (!agent.defaultModel) {
       errors.push('Model selection is required');
     }
     
     return errors;
   };
   ```

---

## Testing Strategy

### Unit Tests

1. **Agent Node Component**
   ```typescript
   // AgentNode.test.tsx
   import { render, screen } from '@testing-library/react';
   import { AgentNode } from './AgentNode';

   const mockAgentData = {
     id: 'test-agent',
     agent: {
       id: 'test-agent',
       name: 'Test Agent',
       // ... other required fields
     },
     badges: { tools: true, mcp: false, guardrails: false },
     state: 'idle' as const,
   };

   test('renders agent node with correct name', () => {
     render(<AgentNode data={mockAgentData} selected={false} />);
     expect(screen.getByText('Test Agent')).toBeInTheDocument();
   });

   test('shows tools badge when tools are configured', () => {
     render(<AgentNode data={mockAgentData} selected={false} />);
     expect(screen.getByTitle('Tools configured')).toBeInTheDocument();
   });
   ```

2. **Badge Extraction Logic**
   ```typescript
   // agentUtils.test.ts
   import { extractBadges } from './agentUtils';

   test('extractBadges returns correct badge states', () => {
     const agent = {
       availableTools: ['tool1', 'tool2'],
       mcpServers: [],
       guardrails: ['guardrail1'],
       // ... other fields
     };

     const badges = extractBadges(agent);
     
     expect(badges.tools).toBe(true);
     expect(badges.mcp).toBe(false);
     expect(badges.guardrails).toBe(true);
   });
   ```

### Integration Tests

1. **Mode Switching**
   ```typescript
   test('switching to agent mode preserves pipeline state', () => {
     // Test implementation
   });
   ```

2. **Agent Configuration**
   ```typescript
   test('agent configuration modal saves changes correctly', () => {
     // Test implementation
   });
   ```

### E2E Tests (Cypress/Playwright)

1. **Complete Agent Creation Flow**
2. **Import/Export Functionality**
3. **Multi-Agent Handoff Configuration**

---

## Future Enhancements

### Near-term (Not in Phase 1)
- Agent conversation simulation
- Template library for common patterns
- Nested agent structures
- Real-time collaboration

### Long-term Vision
- AI-assisted agent configuration
- Performance analytics
- Version control integration
- Agent marketplace

---

## Success Metrics

1. **Usability**
   - Time to create first agent: < 5 minutes
   - Mode switching latency: < 100ms
   - Configuration save time: < 1 second

2. **Adoption**
   - % of users trying agent mode
   - Average agents per configuration
   - Import/export usage rates

3. **Quality**
   - Error rate in agent creation
   - Successful handoff configurations
   - User-reported issues

---

## Appendix

### Design Mockups
[Placeholder for detailed mockups]

### Technical Diagrams
[Placeholder for architecture diagrams]

### User Testing Results
[To be added after testing]