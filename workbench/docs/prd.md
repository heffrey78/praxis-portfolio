Here's a comprehensive **Product Requirements Document (PRD)** for building a **Single Page Application (SPA)** workbench using React Flow, designed for creating AI-powered workflow visualizations like the one in the provided screenshot. This PRD is tailored to the plugin types provided in your `plugins.json` and follows modern UI/UX and design best practices.

---

# **PRD: Workflow Workbench SPA for AI-Powered Flow Creation**

## 1. Overview

This application enables users to visually construct AI-powered workflows by dragging and connecting pre-defined plugins (nodes) using a graphical interface inspired by tools like React Flow. Each plugin has defined input/output data types and may represent a data source, transformation, interaction, or control structure.

---

## 2. Goals

- Provide a clean, intuitive drag-and-drop workbench interface for creating workflows.
- Enforce data flow compatibility between nodes (input/output type validation).
- Visualize execution paths and plugin interactions clearly.
- Persist flows to backend or local storage for future retrieval and execution.

---

## 3. Target Users

- Internal developers or AI practitioners at Mirantis.
- Technical product managers and designers prototyping AI workflows.
- Educators or researchers building explainable AI pipelines.

---

## 4. User Stories

### **Workbench Interaction**
- *As a user*, I want to drag plugins from a toolbox into the canvas so I can start building a workflow.
- *As a user*, I want to connect plugins by dragging from output handles to compatible input handles.
- *As a user*, I want to see tooltips or hints on hover that explain a plugin’s function and data types.
- *As a user*, I want to delete or disconnect nodes and edges easily.
- *As a user*, I want to zoom and pan across large workflows.

### **Validation & Feedback**
- *As a user*, I want to see red indicators or errors if incompatible nodes are connected.
- *As a user*, I want to preview a node’s input/output structure for guidance.
- *As a user*, I want real-time validation to stop me from creating invalid workflows.

### **Persistence & Execution**
- *As a user*, I want to save my workflow and load it later.
- *As a user*, I want to export the graph as JSON or image.
- *As a user*, I want to simulate or test-run a workflow (future milestone).

---

## 5. UI/UX Specification

### 5.1 **Overall Layout**

```
+-----------------+--------------------------------------+
| Toolbox (left)  |       Workflow Canvas (center)       |
|-----------------|--------------------------------------|
| Plugin filters  | + Nodes, connections, zoom, pan     |
| Search bar      | + Dynamic layout & snapping         |
+-----------------+--------------------------------------+
```

### 5.2 **Node Design**

Each node should have:

- **Rounded rectangle card** with:
  - Node Title (bold, centered top)
  - Icon representing plugin type (source, transform, interaction, etc.)
  - Input and Output ports (clearly labeled)
  - Configurable fields (gear icon opens modal)
- **Color by Type**:
  - `Source`: Blue
  - `Transform`: Purple
  - `Interaction`: Orange
  - `Flow/Control`: Green

### 5.3 **Connectors**

- **Handle shape**: Circle
- **Input Handle**: Left side
- **Output Handle**: Right side
- **Connector line**: Curved bezier
  - Green = valid connection
  - Red = invalid (on hover or drop)
- **Dashed** if placeholder/dummy; solid if established.

### 5.4 **Toolbox (Left Sidebar)**

- **Searchable list** of available plugins
- Categorized by `type` (source, transform, interaction, etc.)
- Filter by input/output compatibility
- **Draggable node cards** with:
  - Plugin name
  - Short description (tooltip on hover)

---

## 6. Functional Requirements

### 6.1 Plugin Loading
- Load plugins from `plugins.json`
- Assign each plugin:
  - Unique `id`
  - `inputTypes`, `outputTypes`, `type`

### 6.2 Node Instantiation
- Drag from toolbox → canvas spawns new instance.
- Automatically assign a UUID.
- Allow renaming.

### 6.3 Type Matching Logic
- Each output port has a defined type name.
- Input port only accepts connection if:
  - Input type `= output type`, or
  - Input type is `"string"` and output is `"string"` (fallback behavior).
- Show warning if output is connected to multiple inputs but plugin is not broadcastable.

### 6.4 Node Interaction
- Click → select
- Double click → open config modal
- Right-click → delete / duplicate
- Hover → show input/output data types

---

## 7. Technical Requirements

- **Frontend Framework**: React (with TypeScript)
- **Visualization**: React Flow (https://reactflow.dev/)
- **State Management**: Zustand or Redux
- **Drag & Drop**: Built-in React Flow DnD features
- **Persistence**: LocalStorage and/or API backend (optional)
- **Bundler**: Vite or Webpack

---

## 8. Data Schema

### **Node Instance**
```ts
interface NodeInstance {
  id: string;
  type: string; // plugin name
  label: string;
  inputTypes: PortType[];
  outputTypes: PortType[];
  config?: Record<string, any>;
}
```

### **Edge**
```ts
interface Edge {
  id: string;
  source: string;
  target: string;
  sourceHandle: string;
  targetHandle: string;
}
```

---

## 9. Constraints & Edge Cases

- Prevent feedback loops (plugin connecting to itself).
- Multi-output handling: if a node has multiple outputs, allow the user to choose the handle.
- ConfigFields: if present, node must show a gear icon and config modal.
- Null input/output should be treated as `string` for connection purposes.

---

## 10. Future Enhancements

- Workflow runner/simulator
- Execution status tracking per node
- Support for user-defined custom nodes
- Backend-integrated versioning of workflows
- Collaboration: real-time multi-user editing

---

## 11. Design System

- **Typography**: Inter or Roboto, regular and medium
- **Colors**:
  - Background: #f9f9f9
  - Node border: #e0e0e0
  - Valid connector: #4CAF50
  - Invalid: #F44336
- **Spacing**:
  - 16px margin and padding base
- **Corners**: 8px rounded
- **Shadows**: Subtle (0 2px 4px rgba(0,0,0,0.1))

---
