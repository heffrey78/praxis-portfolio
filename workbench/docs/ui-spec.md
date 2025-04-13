Absolutely — below is a **detailed Design & UX Specification Document** that extends the PRD with deep attention to **node design**, **interaction behavior**, and **workflow construction mechanics**, drawing inspiration from intuitive tools like **n8n**, **Zapier**, and your screenshot.

---

# 🎨 **Workflow Workbench UI/UX Design & Interaction Specification**

> A deep-dive into how different node types should *look, behave, and connect* in the visual flow editor. Covers advanced concepts like parallel branches, conditional logic, and looping structures. Inspired by N8N's intuitive UX and visual clarity.

---

## 🎯 Design Principles

- **Visual Differentiation**: Each node type must be visually distinguishable by shape, color, and icon.
- **Clarity over Complexity**: Connections, logic branches, and transformations should be readable at a glance.
- **Predictive UI**: Users should be guided toward valid interactions without guesswork.
- **Interactivity-Driven**: Nodes are interactive hubs, not static elements.

---

## 🔲 Node Types & Behaviors

### 1. **Source Nodes**
> Represent entry points like file loaders, scrapers, video/audio inputs.

- **Shape**: Left-anchored pill or rectangle with rounded left side (distinct from other nodes)
- **Color**: Cool Blue (`#2196F3`)
- **Icon**: 📂, 🎧, 📹, 🌐 (based on source type)
- **Handles**:
  - Only **right-side output** handles
  - **Label on hose**: Shows output name (`audio_file`, `transcript`)
- **Resizable**: ❌ No
- **Behavior**:
  - First nodes in the graph
  - No input handles
  - Drag-and-drop from toolbox auto-snaps near top-left

---

### 2. **Transform Nodes**
> Modify, analyze, convert input data.

- **Shape**: Rounded rectangle
- **Color**: Purple (`#9C27B0`)
- **Icon**: 🔄, ✂️, 🧠, 📊 (contextual)
- **Handles**:
  - Inputs on the **left** (may be multiple)
  - Outputs on the **right** (may be multiple)
- **Resizable**: ✅ Yes (especially useful for multiple outputs or config-heavy nodes)
- **Behavior**:
  - Accept input from any upstream node
  - Output handles labeled with `outputType.name`
  - If multiple outputs → show connector hoses labeled:
    - `transcript`, `metadata`, etc.
  - On hover: highlight allowed connections

---

### 3. **Interaction Nodes**
> Display messages, ask questions, or collect user input.

- **Shape**: Horizontal capsule (representing dialog)
- **Color**: Orange (`#FF9800`)
- **Icon**: 💬, 🙋‍♀️, 📥
- **Handles**:
  - Input on **left**, Output on **right**
- **Resizable**: ✅ Yes (user prompt text could be longer)
- **Behavior**:
  - Used at branches where user input/interaction occurs
  - Could include embedded mini-input preview
  - Should show an emoji or text snippet to summarize

---

### 4. **Flow Control Nodes (Loop / Conditional / Branch)**
> Manage how execution flows — based on logic.

---

#### 🔁 Loop Node
- **Shape**: Hexagon
- **Color**: Green (`#4CAF50`)
- **Icon**: ♻️ or 🔁
- **Handles**:
  - One Input (left)
  - Two Outputs (right):
    - ➡️ `Next Iteration`
    - ✅ `Exit Loop`
- **Resizable**: ❌ No
- **Behavior**:
  - Visually shows a loop arc (curved connector reconnects to top of looped node)
  - Allows configuration of:
    - Max iterations
    - Loop variable input

---

#### ⚖️ Conditional Node (If / Switch)
- **Shape**: Diamond
- **Color**: Red (`#F44336`)
- **Icon**: ❓ or 🔀
- **Handles**:
  - 1 Input
  - 2+ Outputs: `True`, `False`, `Else`
- **Resizable**: ✅ Yes (if more than 2 branches)
- **Behavior**:
  - Outputs labeled on connector hose
  - Users can specify:
    - Logic rules (modal config)
    - Routing on values
  - On hover: show matching rule

---

### 5. **Composite or Group Nodes**
> Abstract subflows into collapsible units.

- **Shape**: Rectangle with tabs
- **Color**: Light Grey background
- **Resizable**: ✅ Yes
- **Behavior**:
  - Contain multiple child nodes
  - Allow collapsing to declutter canvas
  - Inputs/Outputs mirror those of internal flow
  - Useful for reuse patterns (e.g., "Video Ingestion → Transcript")

---

## 🔗 Connection Hose Design

- **Label**: All hoses display the output field label (e.g. `transcript`, `audio_path`)
- **Color**:
  - **Valid connection**: Green (`#4CAF50`)
  - **Invalid**: Red (`#F44336`)
  - **Dragging**: Blue (`#2196F3`)
- **Style**:
  - **Bezier** by default
  - Dotted during drag
  - Connector ends animate slightly on hover to indicate interactivity
- **Click**:
  - Clicking hose opens a small inline tooltip showing type compatibility and payload preview (if available)

---

## 🧠 Smart Behavior & UX Assistance

- **Snap-to-Grid**: Nodes align on 12px grid
- **Auto-Suggest Connections**: On drop, highlight nodes with compatible types
- **Inline Errors**: Red dot + tooltip if a node is not fully configured or improperly connected
- **Tooltips**:
  - On hover, show node description + expected input/output
- **Minimap View**: Optional overview in bottom-right corner

---

## 🔁 Parallel Outputs & Forking

- Any node with multiple outputTypes will have **multiple output handles**.
- **Branch labels** will show:
  - `transcript`
  - `summary`
  - `metadata`
- **User Flow**:
  - Drag from one handle → create parallel path
  - Hovering over output handle previews label + type
- **Visual cue**:
  - Slight offset of parallel paths to reduce overlap
  - Group arcs with shared origin subtly

---

## 🔄 Loops & Cycles

- Looping visualized as a **curved arc** returning from the last node of the loop body to the loop controller node
- Loop iteration count shown as a badge on the arc
- Configurable from modal (e.g., "loop over array" or "until success")

---

## ⚖️ Conditionals & Branching

- Represented using **diamond nodes**
- Each outbound connection is labeled with its logical condition
- Optional inline **"branch preview"** toggle shows what each path does
- Nodes on branches can be **collapsed into a group**

---

## 🧰 User Capabilities Summary

| Action | Description |
|-------|-------------|
| Drag plugin from toolbox | Spawns a new node |
| Hover over node/port | Shows tooltip, highlights compatible targets |
| Click on node | Opens config sidebar/modal |
| Double click on node label | Rename the node |
| Drag connection | Valid targets highlighted; errors shown if invalid |
| Right-click | Context menu: delete, duplicate, edit config |
| Resize node | Only available on certain types (transforms, interactions) |
| Group nodes | User can select multiple, right-click → "Group" |
| Undo/Redo | Full flow history support |
| Zoom/Pan | Mouse wheel and drag-to-pan canvas |
| Save/Export | Export to JSON, image, or backend |
| Snap-to-grid toggle | Optional UX preference |

---

## 🧭 Visual Enhancements (Optional/Future)

- **Node Execution Status**: Green glow (success), red border (fail), yellow (running)
- **Live Preview**: Small section in transform nodes showing a data sample
- **Flow Navigator Panel**: Collapsible sidebar for tree-view of workflow
- **Keyboard Shortcuts**: E.g., `⌘+Z` for undo, `Delete` to remove node

---

Would you like me to generate **mockups**, **component code**, or a **design system (Figma / Tailwind tokens)** next?