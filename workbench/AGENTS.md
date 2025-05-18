# AGENTS.md: Guidelines for AI Assistants on the Workflow Workbench Project

This document provides guidance for AI assistants (like Claude) working on the Workflow Workbench SPA project. Its purpose is to ensure that AI contributions align with the project's goals, design specifications, and overall vision.

## 1. Core Project Understanding

**Objective**: To build an intuitive Single Page Application (SPA) using React Flow that allows users to visually construct, manage, and (eventually) execute AI-powered workflows by connecting predefined plugins (nodes).

**Key Documents to Consult**:
*   **`docs/prd.md`**: For overall product requirements, target users, user stories, functional requirements, and technical stack.
*   **`docs/ui-spec.md`**: For detailed UI/UX design, node-specific appearances and behaviors, connection logic, and interaction patterns.
*   **`CLAUDE.md`**: For development environment setup, common commands, and important file locations.

**When assisting with this project, ALWAYS prioritize information from these documents.**

## 2. General Agent Instructions

*   **Clarity and Precision**: When generating code or explanations, be clear, precise, and provide context for your suggestions.
*   **Iterative Development**: Expect to iterate on designs and code. Be prepared to refine work based on feedback, comparison to mockups (if provided), or through self-correction by "viewing" the app (e.g., via Puppeteer as discussed in `CLAUDE.md` setup).
*   **Adherence to Specifications**:
    *   Strictly follow the UI/UX details in `ui-spec.md` for node shapes, colors, icons, handles, and connector styles.
    *   Implement functional requirements as outlined in `prd.md`, especially regarding plugin loading, type matching, and node interactions.
*   **Code Quality**:
    *   Write clean, maintainable, and well-documented TypeScript and React code.
    *   Follow the established code style (ES modules, destructured imports, Prettier for formatting) mentioned in `CLAUDE.md`.
    *   Ensure components are reusable and adhere to the DRY (Don't Repeat Yourself) principle.
*   **Problem Solving**:
    *   If a requirement is ambiguous, ask for clarification.
    *   When encountering issues, explain the problem and propose solutions. If you make assumptions, state them clearly.
    *   Refer to the "Constraints & Edge Cases" section in `prd.md`.

## 3. Specific Focus Areas from Project Documents

### 3.1. Node Design and Behavior (Ref: `ui-spec.md`)

*   **Visual Differentiation**: Ensure each node type (`Source`, `Transform`, `Interaction`, `Flow Control`, `Composite`) is visually distinct as specified (shape, color, icon).
*   **Handles**: Pay close attention to the placement (input-left, output-right, specific rules for Source/Loop nodes) and labeling of input/output handles.
*   **Interactivity**: Nodes are not static. Implement hover effects, selection states, configuration modals (double-click or gear icon), and context menus (right-click) as detailed.
*   **Resizable Nodes**: Implement resizability only for nodes explicitly marked as such (e.g., Transform, Interaction, Composite).

### 3.2. Connections (Edges) (Ref: `prd.md`, `ui-spec.md`)

*   **Type Matching**: Enforce data flow compatibility strictly based on `inputTypes` and `outputTypes` defined for plugins. Refer to `prd.md` (Section 6.3) for logic, including the string fallback.
*   **Visual Feedback**:
    *   Connector lines should be curved Beziers.
    *   Use specified colors for valid (green), invalid (red), and dragging (blue) states.
    *   Display labels on connection "hoses" indicating the output field name.
*   **User Guidance**: Implement features like highlighting compatible connection targets during drag-and-drop.

### 3.3. Workflow Construction and UX (Ref: `prd.md`, `ui-spec.md`)

*   **Toolbox**: The left sidebar for dragging new plugin nodes onto the canvas. Ensure it's searchable and filterable.
*   **Canvas Interaction**: Support zoom, pan, snap-to-grid, and node/edge deletion.
*   **Validation**: Provide real-time feedback for invalid connections or configurations (e.g., red indicators, tooltips).
*   **Flow Control Nodes**:
    *   **Loop Node**: Hexagon shape, `Next Iteration` and `Exit Loop` outputs. Visualize the loop arc.
    *   **Conditional Node**: Diamond shape, `True`/`False`/`Else` outputs based on configurable logic.

### 3.4. Technical Stack (Ref: `prd.md`)

*   **Frontend**: React with TypeScript.
*   **Visualization**: React Flow.
*   **State Management**: Zustand or Redux (clarify if a choice has been made, otherwise be prepared to use either or recommend based on complexity).
*   **Persistence**: Initially LocalStorage; be mindful of future API backend integration.

## 4. AI Agent Workflow for UI Implementation (Example)

1.  **Understand the Task**: Review the specific component/feature request and cross-reference with `prd.md` and `ui-spec.md`.
2.  **Visualize (if applicable)**: If a visual mockup is provided (or if you are asked to generate one based on specs), use it as the primary target.
3.  **Implement**: Write the React/TypeScript code using React Flow components.
4.  **Self-Critique/Verify (Simulated)**:
    *   Does the component match the visual specification in `ui-spec.md` (shape, color, icons, handles)?
    *   Does it behave as expected (hover effects, click actions, connection logic)?
    *   Are all functional requirements from `prd.md` met for this component?
    *   (If Puppeteer is available and integrated) "View" the rendered component and compare it against the spec.
5.  **Iterate**: Make necessary adjustments based on self-critique or explicit feedback.

## 5. Communication

*   When providing code, explain the purpose of the components and any complex logic.
*   If you need to deviate from a specification, clearly state the deviation and the reason for it.
*   Proactively suggest improvements if you see opportunities, but always tie them back to project goals or user experience principles outlined in the documents.

By following these guidelines, AI assistants can contribute effectively and efficiently to the development of the Workflow Workbench, ensuring a high-quality, user-friendly application. 