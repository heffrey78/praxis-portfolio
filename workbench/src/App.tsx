import React, { useCallback, useRef, useState, useMemo } from "react";
import ReactFlow, {
  Background,
  Controls,
  ReactFlowProvider,
  useReactFlow,
  Connection,
  Edge,
  Node,
  Panel,
  ConnectionLineType,
  MiniMap,
  DefaultEdgeOptions,
} from "reactflow";
import "reactflow/dist/style.css";

import { PluginNode } from "./components/PluginNode";
import { PluginPanel } from "./components/PluginPanel";
import { ImportModal } from "./components/ImportModal";
import {
  Plugin,
  NodeType,
  NODE_COLORS,
  ConnectionStatus,
  ConfigField,
} from "./types";
import { useWorkflowStore } from "./store/workflowStore";
import { convertReactFlowToYaml } from "./utils/workflowConverter";
import { saveYamlFile } from "./utils/fileUtils";

// Define node types for the flow
const nodeTypes = {
  plugin: PluginNode,
};

// Set default edge options
const defaultEdgeOptions: DefaultEdgeOptions = {
  type: "smoothstep",
  animated: true,
  style: {
    strokeWidth: 2,
  },
  labelShowBg: true,
  labelBgPadding: [4, 2] as [number, number],
  labelBgBorderRadius: 4,
  labelBgStyle: { fill: "rgba(255, 255, 255, 0.8)", fillOpacity: 0.8 },
  labelStyle: { fill: "#333", fontSize: 10 },
};

// Plugin definitions from the YAML files to support all workflows
const pluginData = {
  plugins: [
    // Source Plugins
    {
      type: "source" as NodeType,
      name: "video_open",
      description: "Load video files from disk",
      inputTypes: [
        {
          name: "file_path",
          description: "Path to video file",
          type: "string",
          jsonSchema: null,
        },
      ],
      outputTypes: [
        {
          name: "video_path",
          description: "Path to loaded video file",
          type: "string",
          jsonSchema: null,
        },
        {
          name: "metadata",
          description: "Video metadata (duration, resolution, etc)",
          type: "string",
          jsonSchema: null,
        },
      ],
      configFields: [],
      category: "Media",
    },
    {
      type: "source" as NodeType,
      name: "video_download",
      description: "Download video from URL (YouTube, etc.)",
      inputTypes: [
        {
          name: "video_url",
          description: "URL of the video to download",
          type: "string",
          jsonSchema: null,
        },
      ],
      outputTypes: [
        {
          name: "video_path",
          description: "Path to downloaded video file",
          type: "string",
          jsonSchema: null,
        },
        {
          name: "metadata",
          description: "Video metadata",
          type: "string",
          jsonSchema: null,
        },
      ],
      configFields: [],
      category: "Media",
    },
    {
      type: "source" as NodeType,
      name: "audio_open",
      description: "Load audio files from disk",
      inputTypes: [
        {
          name: "file_path",
          description: "Path to audio file",
          type: "string",
          jsonSchema: null,
        },
      ],
      outputTypes: [
        {
          name: "audio_path",
          description: "Path to loaded audio file",
          type: "string",
          jsonSchema: null,
        },
        {
          name: "audio_metadata",
          description: "Audio metadata (duration, format, etc)",
          type: "string",
          jsonSchema: null,
        },
      ],
      configFields: [],
      category: "Media",
    },
    {
      type: "source" as NodeType,
      name: "load_transcript",
      description: "Load transcript from file",
      inputTypes: [
        {
          name: "file_path",
          description: "Path to transcript file",
          type: "string",
          jsonSchema: null,
        },
      ],
      outputTypes: [
        {
          name: "transcript",
          description: "Loaded transcript text",
          type: "string",
          jsonSchema: null,
        },
      ],
      configFields: [],
      category: "Text",
    },
    {
      type: "source" as NodeType,
      name: "web_scrape",
      description: "Scrape content from a web page",
      inputTypes: [
        {
          name: "url",
          description: "URL of the webpage to scrape",
          type: "string",
          jsonSchema: null,
        },
      ],
      outputTypes: [
        {
          name: "content",
          description: "Scraped web content",
          type: "string",
          jsonSchema: null,
        },
        {
          name: "metadata",
          description: "Page metadata",
          type: "string",
          jsonSchema: null,
        },
      ],
      configFields: [],
      category: "Web",
    },
    {
      type: "source" as NodeType,
      name: "multi_feed_reader",
      description: "Process multiple RSS feeds",
      inputTypes: [
        {
          name: "feed_urls",
          description: "List of feed URLs to process",
          type: "array",
          jsonSchema: null,
        },
      ],
      outputTypes: [
        {
          name: "transcript",
          description: "Combined feed content",
          type: "string",
          jsonSchema: null,
        },
        {
          name: "items",
          description: "Individual feed items",
          type: "array",
          jsonSchema: null,
        },
      ],
      configFields: [
        {
          name: "max_items_per_feed",
          description: "Maximum items to process per feed",
          type: "number",
          required: false,
          default: 10,
        },
      ] as ConfigField[],
      category: "Web",
    },
    {
      type: "source" as NodeType,
      name: "user_input",
      description: "Collect input from the user",
      inputTypes: [],
      outputTypes: [
        {
          name: "input_value",
          description: "Value provided by the user",
          type: "string",
          jsonSchema: null,
        },
      ],
      configFields: [
        {
          name: "prompt",
          description: "Question to ask the user",
          type: "string",
          required: true,
        },
        {
          name: "input_type",
          description: "Type of input to collect",
          type: "string",
          required: false,
          options: ["text", "number", "boolean"],
          default: "text",
        },
      ] as ConfigField[],
      category: "Interaction",
    },

    // Transform Plugins
    {
      type: "transform" as NodeType,
      name: "audio_extract",
      description: "Extract audio from video files",
      inputTypes: [
        {
          name: "video_path",
          description: "Path to video file",
          type: "string",
          jsonSchema: null,
        },
      ],
      outputTypes: [
        {
          name: "audio_path",
          description: "Path to extracted audio file",
          type: "string",
          jsonSchema: null,
        },
        {
          name: "metadata",
          description: "Additional metadata about the extraction",
          type: "string",
          jsonSchema: null,
        },
      ],
      configFields: [],
      category: "Media",
    },
    {
      type: "transform" as NodeType,
      name: "audio_transcribe",
      description: "Transcribe audio to text with timestamps",
      inputTypes: [
        {
          name: "audio_path",
          description: "Path to audio file",
          type: "string",
          jsonSchema: null,
        },
      ],
      outputTypes: [
        {
          name: "transcript",
          description: "Plain transcribed text without timestamps",
          type: "string",
          jsonSchema: null,
        },
        {
          name: "timestamped_text",
          description: "Transcribed text with timestamps",
          type: "string",
          jsonSchema: null,
        },
      ],
      configFields: [],
      category: "Media",
    },
    {
      type: "transform" as NodeType,
      name: "content_summarize",
      description: "Generate a concise summary of content",
      inputTypes: [
        {
          name: "transcript",
          description: "Content to summarize",
          type: "string",
          jsonSchema: null,
        },
      ],
      outputTypes: [
        {
          name: "summary",
          description: "Generated summary",
          type: "string",
          jsonSchema: null,
        },
      ],
      configFields: [],
      category: "Text Analysis",
    },
    {
      type: "transform" as NodeType,
      name: "content_overview",
      description: "Create a structured overview of content",
      inputTypes: [
        {
          name: "transcript",
          description: "Content to analyze",
          type: "string",
          jsonSchema: null,
        },
      ],
      outputTypes: [
        {
          name: "overview",
          description: "Structured content overview",
          type: "string",
          jsonSchema: null,
        },
      ],
      configFields: [],
      category: "Text Analysis",
    },
    {
      type: "transform" as NodeType,
      name: "chapter_detect",
      description: "Detect logical chapters in content",
      inputTypes: [
        {
          name: "transcript",
          description: "Content to analyze",
          type: "string",
          jsonSchema: null,
        },
      ],
      outputTypes: [
        {
          name: "chapters",
          description: "Detected chapters with timestamps",
          type: "array",
          jsonSchema: null,
        },
      ],
      configFields: [],
      category: "Text Analysis",
    },
    {
      type: "transform" as NodeType,
      name: "pdf_to_markdown",
      description: "Convert PDF to Markdown format",
      inputTypes: [
        {
          name: "file_path",
          description: "Path to PDF file",
          type: "string",
          jsonSchema: null,
        },
      ],
      outputTypes: [
        {
          name: "transcript",
          description: "Extracted text in Markdown format",
          type: "string",
          jsonSchema: null,
        },
      ],
      configFields: [
        {
          name: "preserve_tables",
          description: "Preserve table formatting",
          type: "boolean",
          required: false,
          default: true,
        },
      ] as ConfigField[],
      category: "Document",
    },
    {
      type: "transform" as NodeType,
      name: "vector_store",
      description: "Store text in vector database",
      inputTypes: [
        {
          name: "transcript",
          description: "Text to store",
          type: "string",
          jsonSchema: null,
        },
      ],
      outputTypes: [
        {
          name: "store_id",
          description: "ID of the stored vector",
          type: "string",
          jsonSchema: null,
        },
      ],
      configFields: [],
      category: "Data",
    },
    {
      type: "transform" as NodeType,
      name: "text_categorizer",
      description: "Categorize text content",
      inputTypes: [
        {
          name: "transcript",
          description: "Text to categorize",
          type: "string",
          jsonSchema: null,
        },
      ],
      outputTypes: [
        {
          name: "categories",
          description: "Assigned categories",
          type: "array",
          jsonSchema: null,
        },
      ],
      configFields: [],
      category: "Text Analysis",
    },
    {
      type: "transform" as NodeType,
      name: "git_diff_handling",
      description: "Process git diff information",
      inputTypes: [],
      outputTypes: [
        {
          name: "git_diff",
          description: "Git diff content",
          type: "string",
          jsonSchema: null,
        },
      ],
      configFields: [],
      category: "Version Control",
    },
    {
      type: "transform" as NodeType,
      name: "commit_message_generation",
      description: "Generate git commit message",
      inputTypes: [
        {
          name: "git_diff",
          description: "Git diff content",
          type: "string",
          jsonSchema: null,
        },
      ],
      outputTypes: [
        {
          name: "commit_message",
          description: "Generated commit message",
          type: "string",
          jsonSchema: null,
        },
      ],
      configFields: [],
      category: "Version Control",
    },

    // Interaction Plugins
    {
      type: "interaction" as NodeType,
      name: "interactive_prompt",
      description: "Prompt user for input",
      inputTypes: [
        {
          name: "prompt",
          description: "Prompt to display",
          type: "string",
          jsonSchema: null,
        },
      ],
      outputTypes: [
        {
          name: "user_input",
          description: "User's response",
          type: "string",
          jsonSchema: null,
        },
      ],
      configFields: [],
      category: "User Interaction",
    },
    {
      type: "interaction" as NodeType,
      name: "user_confirmation",
      description: "Ask the user for confirmation before proceeding",
      inputTypes: [
        {
          name: "prompt",
          description: "Message to display to the user",
          type: "string",
          jsonSchema: null,
        },
      ],
      outputTypes: [
        {
          name: "result",
          description: "User's response (true/false)",
          type: "boolean",
          jsonSchema: null,
        },
      ],
      configFields: [],
      category: "User Interaction",
    },
    {
      type: "interaction" as NodeType,
      name: "nano_editor",
      description: "Open text in nano editor",
      inputTypes: [
        {
          name: "commit_message",
          description: "Text to edit",
          type: "string",
          jsonSchema: null,
        },
      ],
      outputTypes: [
        {
          name: "edited_text",
          description: "Edited text",
          type: "string",
          jsonSchema: null,
        },
      ],
      configFields: [],
      category: "User Interaction",
    },
    {
      type: "interaction" as NodeType,
      name: "commit_confirmation",
      description: "Confirm and execute git commit",
      inputTypes: [
        {
          name: "commit_message",
          description: "Commit message",
          type: "string",
          jsonSchema: null,
        },
      ],
      outputTypes: [
        {
          name: "commit_confirmed",
          description: "Whether commit was confirmed",
          type: "boolean",
          jsonSchema: null,
        },
        {
          name: "commit_result",
          description: "Result of commit operation",
          type: "string",
          jsonSchema: null,
        },
      ],
      configFields: [],
      category: "Version Control",
    },

    // Flow Control Plugins
    {
      type: "flow-loop" as NodeType,
      name: "loop_controller",
      description: "Loop over a collection or until condition",
      inputTypes: [
        {
          name: "items",
          description: "Collection to iterate over",
          type: "array",
          jsonSchema: null,
        },
      ],
      outputTypes: [
        {
          name: "next_iteration",
          description: "Start of next loop iteration",
          type: "unknown",
          jsonSchema: null,
        },
        {
          name: "exit_loop",
          description: "Path followed when loop completes",
          type: "unknown",
          jsonSchema: null,
        },
      ],
      configFields: [
        {
          name: "condition",
          description: "Loop condition expression",
          type: "string",
          required: false,
        },
        {
          name: "max_iterations",
          description: "Maximum number of iterations",
          type: "number",
          required: false,
          default: 100,
        },
      ] as ConfigField[],
      category: "Flow Control",
    },
    {
      type: "flow-conditional" as NodeType,
      name: "if_condition",
      description: "Branch workflow based on a condition",
      inputTypes: [
        {
          name: "condition",
          description: "Boolean expression to evaluate",
          type: "boolean",
          jsonSchema: null,
        },
      ],
      outputTypes: [
        {
          name: "true",
          description: "Path followed when condition is true",
          type: "unknown",
          jsonSchema: null,
        },
        {
          name: "false",
          description: "Path followed when condition is false",
          type: "unknown",
          jsonSchema: null,
        },
      ],
      configFields: [],
      category: "Flow Control",
    },
    {
      type: "flow-conditional" as NodeType,
      name: "switch",
      description: "Multi-way branch based on value",
      inputTypes: [
        {
          name: "value",
          description: "Value to evaluate",
          type: "string",
          jsonSchema: null,
        },
      ],
      outputTypes: [
        {
          name: "case_1",
          description: "First case branch",
          type: "unknown",
          jsonSchema: null,
        },
        {
          name: "case_2",
          description: "Second case branch",
          type: "unknown",
          jsonSchema: null,
        },
        {
          name: "default",
          description: "Default case branch",
          type: "unknown",
          jsonSchema: null,
        },
      ],
      configFields: [
        {
          name: "cases",
          description: "Case values to match",
          type: "array",
          required: true,
        },
      ] as ConfigField[],
      category: "Flow Control",
    },
  ] as Plugin[],
};

function WorkflowBuilder() {
  const { project, fitView } = useReactFlow();
  const reactFlowWrapper = useRef<HTMLDivElement>(null);
  const { nodes, edges, onNodesChange, onEdgesChange, addNode, addConnection } =
    useWorkflowStore((state) => ({
      nodes: state.nodes,
      edges: state.edges,
      onNodesChange: state.onNodesChange,
      onEdgesChange: state.onEdgesChange,
      addNode: state.addNode,
      addConnection: state.addConnection,
    }));
  const { workflowName } = useWorkflowStore((state) => ({
    workflowName: state.workflowName,
  }));

  const [connectionStatus, setConnectionStatus] = useState<ConnectionStatus>(
    ConnectionStatus.Valid
  );

  // --- Process Edges for Selection Styling --- //
  const processedEdges = useMemo(() => {
    return edges.map((edge) => {
      if (edge.selected) {
        return {
          ...edge,
          style: {
            ...edge.style, // Keep original style (like color from onConnect)
            strokeWidth: parseFloat(String(edge.style?.strokeWidth ?? 2)) + 1.5,
            stroke: "#3b82f6", // Apply a distinct blue selection color
          },
          // zIndex: 1000, // Optional: Bring selected edges to the front
        };
      }
      return edge; // Return original edge if not selected
    });
  }, [edges]);
  // --- End Edge Processing --- //

  // --- Context Menu State --- //
  const [menu, setMenu] = useState<{
    id: string;
    top: number;
    left: number;
    type: "node" | "edge";
  } | null>(null);
  // --- End Context Menu State --- //

  // --- Import Modal State --- //
  const [isImportModalOpen, setIsImportModalOpen] = useState(false);
  // --- End Import Modal State --- //

  const isValidConnection = useCallback((connection: Connection): boolean => {
    const currentNodes = useWorkflowStore.getState().nodes;
    const sourceNode = currentNodes.find(
      (node) => node.id === connection.source
    );
    const targetNode = currentNodes.find(
      (node) => node.id === connection.target
    );

    if (!sourceNode || !targetNode || !sourceNode.data || !targetNode.data)
      return false;

    const sourceHandle = connection.sourceHandle?.replace("output-", "") || "";
    const targetHandle = connection.targetHandle?.replace("input-", "") || "";

    const sourceOutput = sourceNode.data.outputTypes.find(
      (output: { name: string; type: string }) => output.name === sourceHandle
    );
    const targetInput = targetNode.data.inputTypes.find(
      (input: { name: string; type: string }) => input.name === targetHandle
    );

    if (!sourceOutput || !targetInput) return false;

    if (sourceOutput.type === targetInput.type) {
      return true;
    }

    if (targetInput.type === "unknown" || sourceOutput.type === "unknown") {
      return true;
    }

    if (
      sourceOutput.type === "string" &&
      (targetInput.type === "string" || targetInput.type === "any")
    ) {
      return true;
    }

    return false;
  }, []);

  const onDragOver = useCallback((event: React.DragEvent) => {
    event.preventDefault();
    event.dataTransfer.dropEffect = "move";
  }, []);

  const onDrop = useCallback(
    (event: React.DragEvent) => {
      event.preventDefault();

      if (!reactFlowWrapper.current) return;

      const reactFlowBounds = reactFlowWrapper.current.getBoundingClientRect();
      const pluginData: Plugin = JSON.parse(
        event.dataTransfer.getData("application/reactflow")
      );

      const position = project({
        x: event.clientX - reactFlowBounds.left,
        y: event.clientY - reactFlowBounds.top,
      });

      if (pluginData.type === "source") {
        position.x = 50;
      }

      addNode(pluginData, position);

      setTimeout(() => {
        fitView({ padding: 0.2 });
      }, 50);
    },
    [project, fitView, addNode]
  );

  const onConnectStart = useCallback(() => {
    setConnectionStatus(ConnectionStatus.Dragging);
  }, []);

  const onConnectEnd = useCallback(() => {
    setConnectionStatus(ConnectionStatus.Valid);
  }, []);

  const onConnect = useCallback(
    (params: Connection) => {
      if (!isValidConnection(params)) {
        setConnectionStatus(ConnectionStatus.Invalid);
        setTimeout(() => setConnectionStatus(ConnectionStatus.Valid), 1000);
        console.warn("Invalid connection: type mismatch");
        return;
      }

      if (!params.source || !params.target) return;

      const currentNodes = useWorkflowStore.getState().nodes;
      const sourceNode = currentNodes.find((node) => node.id === params.source);
      const sourceType = sourceNode?.data.type || "default";
      const sourceHandle = params.sourceHandle?.replace("output-", "") || "";

      const newConnection: Edge = {
        id: `${params.source}-${params.sourceHandle}-${params.target}-${params.targetHandle}`,
        source: params.source,
        target: params.target,
        sourceHandle: params.sourceHandle,
        targetHandle: params.targetHandle,
        type: "smoothstep",
        animated: true,
        label: sourceHandle,
        style: {
          strokeWidth: 2,
          stroke: NODE_COLORS[sourceType as NodeType] || "#888",
        },
      };

      addConnection(newConnection);
    },
    [addConnection, isValidConnection]
  );

  // --- Context Menu Handlers --- //
  const onNodeContextMenu = useCallback(
    (event: React.MouseEvent, node: Node) => {
      event.preventDefault();
      const pane = reactFlowWrapper.current?.getBoundingClientRect();
      if (!pane) return;
      setMenu({
        id: node.id,
        top: event.clientY - pane.top,
        left: event.clientX - pane.left,
        type: "node",
      });
    },
    [setMenu]
  );

  const onEdgeContextMenu = useCallback(
    (event: React.MouseEvent, edge: Edge) => {
      event.preventDefault();
      const pane = reactFlowWrapper.current?.getBoundingClientRect();
      if (!pane) return;
      setMenu({
        id: edge.id,
        top: event.clientY - pane.top,
        left: event.clientX - pane.left,
        type: "edge",
      });
    },
    [setMenu]
  );

  const onPaneClick = useCallback(() => setMenu(null), [setMenu]);
  // --- End Context Menu Handlers --- //

  // --- Export Handler --- //
  const handleExport = useCallback(() => {
    const currentNodes = useWorkflowStore.getState().nodes;
    const currentEdges = useWorkflowStore.getState().edges;
    if (currentNodes.length === 0) {
      alert("Cannot export an empty workflow."); // Or use a more sophisticated notification
      return;
    }
    try {
      const yamlString = convertReactFlowToYaml(currentNodes, currentEdges);
      const filename = `${workflowName || "workflow"}.yaml`;
      saveYamlFile(yamlString, filename);
    } catch (error) {
      console.error("Export failed:", error);
      alert(
        `Export failed: ${
          error instanceof Error ? error.message : String(error)
        }`
      );
    }
  }, [workflowName]); // Dependency on workflowName for filename
  // --- End Export Handler --- //

  const getConnectionLineStyle = () => {
    switch (connectionStatus) {
      case ConnectionStatus.Valid:
        return { stroke: "#4CAF50" };
      case ConnectionStatus.Invalid:
        return { stroke: "#F44336" };
      case ConnectionStatus.Dragging:
        return { stroke: "#2196F3", strokeDasharray: "5,5" };
      default:
        return { stroke: "#888" };
    }
  };

  return (
    <div className="flex h-screen bg-slate-50">
      <PluginPanel plugins={pluginData.plugins} />
      <div
        ref={reactFlowWrapper}
        className="flex-1"
        style={{ height: "100vh" }}
      >
        <ReactFlow
          nodes={nodes}
          edges={processedEdges}
          nodeTypes={nodeTypes}
          onNodesChange={onNodesChange}
          onEdgesChange={onEdgesChange}
          defaultEdgeOptions={defaultEdgeOptions}
          connectionLineType={ConnectionLineType.SmoothStep}
          connectionLineStyle={getConnectionLineStyle()}
          onConnectStart={onConnectStart}
          onConnectEnd={onConnectEnd}
          onDragOver={onDragOver}
          onDrop={onDrop}
          onConnect={onConnect}
          onNodeContextMenu={onNodeContextMenu}
          onEdgeContextMenu={onEdgeContextMenu}
          onPaneClick={onPaneClick}
          fitView
          minZoom={0.2}
          maxZoom={1.5}
          selectionKeyCode="Shift"
          multiSelectionKeyCode="Control"
          snapToGrid={true}
          snapGrid={[12, 12]}
          selectNodesOnDrag={false}
        >
          <Background color="#aaa" gap={12} size={1} />
          <Controls showInteractive={false} />
          <MiniMap
            nodeColor={(node) => {
              const nodeType = node.data?.type as NodeType;
              return NODE_COLORS[nodeType] || "#d9d9d9";
            }}
            style={{ height: 120 }}
            zoomable
            pannable
          />

          <Panel
            position="top-left"
            className="p-3 m-4 bg-white rounded shadow"
          >
            <h3 className="font-semibold text-gray-700 text-md">
              Workflow Workbench
            </h3>
            <div className="mt-1 text-xs text-gray-500">
              Drag plugins from the sidebar to build your workflow
            </div>
            {/* Action Buttons Panel */}
            <div className="flex flex-col mt-4 space-y-2">
              <button
                onClick={() => setIsImportModalOpen(true)}
                className="inline-flex justify-center w-full px-4 py-2 text-sm font-medium text-white bg-indigo-600 border border-transparent rounded-md shadow-sm hover:bg-indigo-700 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-indigo-500"
              >
                Import Workflow
              </button>
              {edges.length > 0 && (
                <button
                  onClick={handleExport}
                  className="inline-flex justify-center w-full px-4 py-2 text-sm font-medium text-gray-700 bg-white border border-gray-300 rounded-md shadow-sm hover:bg-gray-50 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-gray-500"
                >
                  Export Workflow (YAML)
                </button>
              )}
            </div>
            {/* End Action Buttons Panel */}
            <div className="flex flex-wrap gap-2 mt-3 text-xs">
              <div
                className="flex items-center p-1 rounded"
                style={{ backgroundColor: `${NODE_COLORS.source}20` }}
              >
                <div
                  className="w-3 h-3 mr-1 rounded-full"
                  style={{ backgroundColor: NODE_COLORS.source }}
                ></div>
                <span>Source</span>
              </div>
              <div
                className="flex items-center p-1 rounded"
                style={{ backgroundColor: `${NODE_COLORS.transform}20` }}
              >
                <div
                  className="w-3 h-3 mr-1 rounded-full"
                  style={{ backgroundColor: NODE_COLORS.transform }}
                ></div>
                <span>Transform</span>
              </div>
              <div
                className="flex items-center p-1 rounded"
                style={{
                  backgroundColor: `${NODE_COLORS["flow-conditional"]}20`,
                }}
              >
                <div
                  className="w-3 h-3 mr-1 rounded-full"
                  style={{ backgroundColor: NODE_COLORS["flow-conditional"] }}
                ></div>
                <span>Conditional</span>
              </div>
              <div
                className="flex items-center p-1 rounded"
                style={{ backgroundColor: `${NODE_COLORS["flow-loop"]}20` }}
              >
                <div
                  className="w-3 h-3 mr-1 rounded-full"
                  style={{ backgroundColor: NODE_COLORS["flow-loop"] }}
                ></div>
                <span>Loop</span>
              </div>
              <div
                className="flex items-center p-1 rounded"
                style={{ backgroundColor: `${NODE_COLORS.interaction}20` }}
              >
                <div
                  className="w-3 h-3 mr-1 rounded-full"
                  style={{ backgroundColor: NODE_COLORS.interaction }}
                ></div>
                <span>Interaction</span>
              </div>
            </div>
          </Panel>

          <Panel
            position="bottom-center"
            className="p-2 mb-4 bg-white rounded shadow"
          >
            <div className="text-xs text-gray-500">
              <kbd className="px-1 py-0.5 bg-gray-100 border border-gray-300 rounded">
                Delete
              </kbd>{" "}
              to remove node •
              <kbd className="ml-2 px-1 py-0.5 bg-gray-100 border border-gray-300 rounded">
                Shift
              </kbd>{" "}
              + click to select •
              <kbd className="ml-2 px-1 py-0.5 bg-gray-100 border border-gray-300 rounded">
                Ctrl
              </kbd>{" "}
              + drag to select multiple
            </div>
          </Panel>
        </ReactFlow>
      </div>

      {/* --- Context Menu Component --- */}
      {menu && (
        <ContextMenu
          id={menu.id}
          top={menu.top}
          left={menu.left}
          type={menu.type}
          onClose={() => setMenu(null)}
        />
      )}
      {/* --- End Context Menu Component --- */}

      {/* --- Import Modal Component --- */}
      {isImportModalOpen && (
        <ImportModal
          isOpen={isImportModalOpen}
          onClose={() => setIsImportModalOpen(false)}
          availablePlugins={pluginData.plugins}
        />
      )}
      {/* --- End Import Modal Component --- */}
    </div>
  );
}

// --- Context Menu Component Definition --- //
interface ContextMenuProps {
  id: string;
  top: number;
  left: number;
  type: "node" | "edge";
  onClose: () => void;
}

const ContextMenu: React.FC<ContextMenuProps> = ({
  id,
  top,
  left,
  type,
  onClose,
}) => {
  const { removeNode, onEdgesChange } = useWorkflowStore((state) => ({
    removeNode: state.removeNode,
    onEdgesChange: state.onEdgesChange,
  }));

  const handleDelete = () => {
    console.log(`[ContextMenu] Deleting ${type} with id: ${id}`);
    if (type === "node") {
      removeNode(id);
    } else if (type === "edge") {
      // Trigger edge removal via onEdgesChange, standard React Flow way
      onEdgesChange([{ type: "remove", id }]);
    }
    onClose();
  };

  return (
    <div
      style={{ top, left }}
      className="absolute z-50 bg-white border border-gray-200 rounded shadow-md"
      // onClick={(e) => e.stopPropagation()} // Prevent closing when clicking inside menu
    >
      <button
        onClick={handleDelete}
        className="block w-full px-4 py-2 text-sm text-left text-red-600 hover:bg-red-50"
      >
        Delete {type === "node" ? "Node" : "Edge"}
      </button>
      {/* Add other context menu items here if needed */}
    </div>
  );
};
// --- End Context Menu Component Definition --- //

function App() {
  return (
    <ReactFlowProvider>
      <WorkflowBuilder />
    </ReactFlowProvider>
  );
}

export default App;
