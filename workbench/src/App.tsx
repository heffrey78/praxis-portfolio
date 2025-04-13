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
  NodeChange,
  // Remove unused specific types
  // NodeSelectionChange,
  // NodePositionChange,
  // NodeDimensionChange,
  // NodeRemoveChange,
} from "reactflow";
import "reactflow/dist/style.css";

import { PluginNode } from "./components/PluginNode";
import { PluginPanel } from "./components/PluginPanel";
import { ImportModal } from "./components/ImportModal";
import { Plugin, NodeType, NODE_COLORS, ConnectionStatus } from "./types";
import { useWorkflowStore } from "./store/workflowStore";
import { convertReactFlowToYaml } from "./utils/workflowConverter";
import { saveYamlFile } from "./utils/fileUtils";
import { canConnectTypes } from "./utils/compatibilityUtils";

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
    {
      type: "transform" as NodeType,
      name: "audio_extract",
      description: "Extracts audio from video file",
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
          name: "metadata",
          description: "Additional metadata about the extraction",
          type: "string",
          jsonSchema: null,
        },
        {
          name: "audio_path",
          description: "Path to extracted audio file",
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
      description: "Loads audio from local file",
      inputTypes: [
        {
          name: "file_path",
          description: "Path to local audio file",
          type: "string",
          jsonSchema: null,
        },
      ],
      outputTypes: [
        {
          name: "audio_metadata",
          description: "Metadata about the audio file",
          type: "string",
          jsonSchema: null,
        },
        {
          name: "audio_file",
          description: "Single audio file to process",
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
      description: "Transcribes audio to text",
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
        {
          name: "segments",
          description: "List of timed segments",
          type: "array",
          jsonSchema: null,
        },
        {
          name: "transcript_path",
          description: "Path to the transcript file",
          type: "string",
          jsonSchema: null,
        },
        {
          name: "segments_path",
          description: "Path to the segments JSON file",
          type: "string",
          jsonSchema: null,
        },
        {
          name: "metadata",
          description: "Additional metadata about the transcription",
          type: "object",
          jsonSchema: null,
        },
      ],
      configFields: [],
      category: "Media",
    },
    {
      type: "transform" as NodeType,
      name: "chapter_detect",
      description: "Detects chapters in text",
      inputTypes: [
        {
          name: "transcript",
          description: "Single text transcript to analyze",
          type: "string",
          jsonSchema: null,
        },
      ],
      outputTypes: [
        {
          name: "chapters",
          description: "Detected chapter segments with titles and timestamps",
          type: "array",
          jsonSchema: null,
        },
      ],
      configFields: [],
      category: "Text Analysis",
    },
    {
      type: "transform" as NodeType,
      name: "code_structure",
      description: "Analyzes code structure",
      inputTypes: [
        {
          name: "root_dir",
          description: "Root directory to analyze",
          type: "string",
          jsonSchema: null,
        },
        {
          name: "output_dir",
          description: "Directory to save output files",
          type: "string",
          jsonSchema: null,
        },
      ],
      outputTypes: [
        {
          name: "uml_file",
          description: "Path to the generated PlantUML file",
          type: "string",
          jsonSchema: null,
        },
        {
          name: "json_file",
          description: "Path to the generated JSON structure file",
          type: "string",
          jsonSchema: null,
        },
      ],
      configFields: [],
      category: "Development",
    },
    {
      type: "interaction" as NodeType,
      name: "commit_confirmation",
      description: "Confirms and executes git commit",
      inputTypes: [
        {
          name: "commit_message",
          description: "The commit message to use for the git commit",
          type: "string",
          jsonSchema: null,
        },
      ],
      outputTypes: [
        {
          name: "confirmation",
          description:
            "Boolean indicating whether the commit was confirmed by user",
          type: "boolean",
          jsonSchema: null,
        },
        {
          name: "result",
          description: "Result message from the git commit operation",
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
      description: "Generates git commit message from diff",
      inputTypes: [
        {
          name: "git_diff",
          description: "The diff of the staged changes in the git repository.",
          type: "string",
          jsonSchema: null,
        },
      ],
      outputTypes: [
        {
          name: "commit_message",
          description: "The generated commit message based on the git diff.",
          type: "string",
          jsonSchema: null,
        },
      ],
      configFields: [],
      category: "Version Control",
    },
    {
      type: "transform" as NodeType,
      name: "content_overview",
      description: "Generates overview, key points, and questions from text",
      inputTypes: [
        {
          name: "transcript",
          description: "Single text transcript to analyze",
          type: "string",
          jsonSchema: null,
        },
      ],
      outputTypes: [
        {
          name: "overview",
          description: "High-level overview of the content",
          type: "string",
          jsonSchema: null,
        },
        {
          name: "key_questions",
          description: "Important questions raised in the content",
          type: "string",
          jsonSchema: null,
        },
        {
          name: "key_points",
          description: "Main points and takeaways from the content",
          type: "string",
          jsonSchema: null,
        },
      ],
      configFields: [],
      category: "Text Analysis",
    },
    {
      type: "transform" as NodeType,
      name: "content_qa",
      description: "Generates Q&A pairs from text",
      inputTypes: [
        {
          name: "transcript",
          description: "Single text transcript to analyze",
          type: "string",
          jsonSchema: null,
        },
        {
          name: "chapters",
          description: "Chapter segments to structure Q&A around",
          type: "array",
          jsonSchema: null,
        },
      ],
      outputTypes: [
        {
          name: "qa_pairs",
          description: "Generated question-answer pairs from the content",
          type: "array",
          jsonSchema: null,
        },
      ],
      configFields: [],
      category: "Text Analysis",
    },
    {
      type: "transform" as NodeType,
      name: "content_summarize",
      description: "Generates summary, key points, and themes from text",
      inputTypes: [
        {
          name: "text",
          description: "Text content to summarize",
          type: "string",
          jsonSchema: null,
        },
      ],
      outputTypes: [
        {
          name: "summary",
          description: "High-level summary of the content",
          type: "string",
          jsonSchema: null,
        },
        {
          name: "key_points",
          description: "List of key points from the content",
          type: "array",
          jsonSchema: null,
        },
        {
          name: "themes",
          description: "List of identified themes",
          type: "array",
          jsonSchema: null,
        },
        {
          name: "metadata",
          description: "Additional metadata about the summarization",
          type: "object",
          jsonSchema: null,
        },
      ],
      configFields: [],
      category: "Text Analysis",
    },
    {
      type: "interaction" as NodeType,
      name: "display_message",
      description: "Displays a message to the user",
      inputTypes: [
        {
          name: "message",
          description: "Message to display",
          type: "string",
          jsonSchema: null,
        },
      ],
      outputTypes: [],
      configFields: [],
      category: "User Interaction",
    },
    {
      type: "transform" as NodeType,
      name: "documentation_updater",
      description: "Updates documentation based on git diff",
      inputTypes: [
        {
          name: "git_diff",
          description: "The git diff showing staged changes",
          type: "string",
          jsonSchema: null,
        },
      ],
      outputTypes: [
        {
          name: "confirmation",
          description:
            "Boolean indicating whether the documentation was updated",
          type: "boolean",
          jsonSchema: null,
        },
      ],
      configFields: [],
      category: "Development",
    },
    {
      type: "source" as NodeType,
      name: "git_diff_handling",
      description: "Gets the current git diff",
      inputTypes: [],
      outputTypes: [
        {
          name: "git_diff",
          description: "The diff of the staged changes in the git repository.",
          type: "string",
          jsonSchema: null,
        },
      ],
      configFields: [],
      category: "Version Control",
    },
    {
      type: "interaction" as NodeType,
      name: "interactive_prompt",
      description: "Prompts the user for input",
      inputTypes: [
        {
          name: "prompt",
          description: "Prompt message to display",
          type: "string",
          jsonSchema: null,
        },
      ],
      outputTypes: [
        {
          name: "response",
          description: "User response to the prompt",
          type: "string",
          jsonSchema: null,
        },
      ],
      configFields: [],
      category: "User Interaction",
    },
    {
      type: "source" as NodeType,
      name: "load_transcript",
      description: "Loads a transcript from a file",
      inputTypes: [
        {
          name: "file_path",
          description: "Transcript file to load",
          type: "string",
          jsonSchema: null,
        },
      ],
      outputTypes: [
        {
          name: "transcript",
          description: "Full text transcript",
          type: "string",
          jsonSchema: null,
        },
      ],
      configFields: [],
      category: "Text",
    },
    {
      type: "flow-loop" as NodeType,
      name: "loop_controller",
      description: "Controls looping over items",
      inputTypes: [
        {
          name: "items",
          description: "Items to loop over",
          type: "array",
          jsonSchema: null,
        },
      ],
      outputTypes: [
        {
          name: "loop_body",
          description: "Executes for each item",
          type: "unknown",
          jsonSchema: null,
        },
        {
          name: "loop_exit",
          description: "Executes after loop finishes",
          type: "unknown",
          jsonSchema: null,
        },
      ],
      configFields: [],
      category: "Flow Control",
    },
    {
      type: "transform" as NodeType,
      name: "madlibs_generator",
      description: "Generates Mad Libs template",
      inputTypes: [
        {
          name: "topic",
          description: "Topic for Mad Libs",
          type: "string",
          jsonSchema: null,
        },
      ],
      outputTypes: [
        {
          name: "template",
          description: "Mad Libs template text",
          type: "string",
          jsonSchema: null,
        },
      ],
      configFields: [],
      category: "Fun",
    },
    {
      type: "transform" as NodeType,
      name: "madlibs_processor",
      description: "Fills Mad Libs template",
      inputTypes: [
        {
          name: "template",
          description: "Mad Libs template",
          type: "string",
          jsonSchema: null,
        },
        {
          name: "answers",
          description: "User answers for blanks",
          type: "object",
          jsonSchema: null,
        },
      ],
      outputTypes: [
        {
          name: "filled_story",
          description: "Completed Mad Libs story",
          type: "string",
          jsonSchema: null,
        },
      ],
      configFields: [],
      category: "Fun",
    },
    {
      type: "transform" as NodeType,
      name: "multi_audio_extract",
      description: "Extracts audio from multiple videos",
      inputTypes: [
        {
          name: "video_files",
          description: "List of video files to process",
          type: "array",
          jsonSchema: null,
        },
      ],
      outputTypes: [
        {
          name: "audio_files",
          description: "List of extracted audio files",
          type: "array",
          jsonSchema: null,
        },
        {
          name: "audio_metadata",
          description: "Metadata about the extracted audio files",
          type: "array",
          jsonSchema: null,
        },
      ],
      configFields: [],
      category: "Media",
    },
    {
      type: "transform" as NodeType,
      name: "multi_audio_transcribe",
      description: "Transcribes multiple audio files",
      inputTypes: [
        {
          name: "audio_files",
          description: "List of audio files to transcribe",
          type: "array",
          jsonSchema: null,
        },
      ],
      outputTypes: [
        {
          name: "transcripts",
          description: "List of transcription results",
          type: "array",
          jsonSchema: null,
        },
        {
          name: "metadata",
          description: "Additional metadata about the transcription process",
          type: "array",
          jsonSchema: null,
        },
      ],
      configFields: [],
      category: "Media",
    },
    {
      type: "source" as NodeType,
      name: "multi_feed_reader",
      description: "Reads multiple RSS feeds",
      inputTypes: [
        {
          name: "feed_urls",
          description: "List of RSS feed URLs to process",
          type: "array",
          jsonSchema: null,
        },
      ],
      outputTypes: [
        {
          name: "feed_items",
          description: "List of processed feed items",
          type: "array",
          jsonSchema: null,
        },
        {
          name: "text",
          description: "Combined feed content in text format",
          type: "string",
          jsonSchema: null,
        },
        {
          name: "feed_metadata",
          description: "Metadata about the feed processing",
          type: "array",
          jsonSchema: null,
        },
      ],
      configFields: [],
      category: "Web",
    },
    {
      type: "source" as NodeType,
      name: "multi_video_download",
      description: "Downloads multiple videos from URLs",
      inputTypes: [
        {
          name: "urls",
          description: "List of video URLs to download",
          type: "array",
          jsonSchema: null,
        },
      ],
      outputTypes: [
        {
          name: "video_files",
          description: "List of downloaded video files",
          type: "array",
          jsonSchema: null,
        },
        {
          name: "video_metadata",
          description: "Metadata about the downloaded videos",
          type: "array",
          jsonSchema: null,
        },
      ],
      configFields: [],
      category: "Media",
    },
    {
      type: "interaction" as NodeType,
      name: "nano_editor",
      description: "Opens text in nano editor",
      inputTypes: [
        {
          name: "text",
          description: "Text content to edit in nano editor",
          type: "string",
          jsonSchema: null,
        },
      ],
      outputTypes: [
        {
          name: "edited_text",
          description: "Edited text content",
          type: "string",
          jsonSchema: null,
        },
      ],
      configFields: [],
      category: "User Interaction",
    },
    {
      type: "transform" as NodeType,
      name: "pdf_to_markdown",
      description: "Converts PDF to Markdown",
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
          name: "markdown_text",
          description: "Extracted text in Markdown format",
          type: "string",
          jsonSchema: null,
        },
        {
          name: "document_metadata",
          description: "Metadata about the PDF document",
          type: "object",
          jsonSchema: null,
        },
      ],
      configFields: [
        {
          name: "preserve_tables",
          description: "Attempt to preserve tables",
          type: "boolean",
          required: false,
          default: true,
        },
      ],
      category: "Document",
    },
    {
      type: "transform" as NodeType,
      name: "text_categorizer",
      description: "Categorizes text content",
      inputTypes: [
        {
          name: "text",
          description: "Text content to categorize",
          type: "string",
          jsonSchema: null,
        },
      ],
      outputTypes: [
        {
          name: "categories",
          description: "List of identified categories",
          type: "array",
          jsonSchema: null,
        },
        {
          name: "confidence_scores",
          description: "Dictionary mapping categories to confidence scores",
          type: "object",
          jsonSchema: null,
        },
      ],
      configFields: [],
      category: "Text Analysis",
    },
    {
      type: "transform" as NodeType,
      name: "transcripts_merge",
      description: "Merges multiple transcripts",
      inputTypes: [
        {
          name: "transcripts",
          description: "List of transcripts to merge",
          type: "array",
          jsonSchema: null,
        },
      ],
      outputTypes: [
        {
          name: "merge_metadata",
          description: "Information about the merge operation",
          type: "object",
          jsonSchema: null,
        },
        {
          name: "transcript",
          description: "Combined transcript text",
          type: "string",
          jsonSchema: null,
        },
      ],
      configFields: [],
      category: "Text",
    },
    {
      type: "transform" as NodeType,
      name: "vector_store",
      description: "Stores text in vector database",
      inputTypes: [
        {
          name: "text_content",
          description: "Text content to vectorize",
          type: "string",
          jsonSchema: null,
        },
      ],
      outputTypes: [
        {
          name: "collection_reference",
          description: "Reference to the vector store collection",
          type: "string",
          jsonSchema: null,
        },
        {
          name: "metadata",
          description:
            "Metadata about the vectorization process (counts, etc.)",
          type: "object",
          jsonSchema: null,
        },
      ],
      configFields: [
        {
          name: "chunk_size",
          description: "Size of text chunks",
          type: "number",
          required: false,
          default: 512,
        },
      ],
      category: "Data",
    },
    {
      type: "source" as NodeType,
      name: "video_download",
      description: "Downloads a video from URL",
      inputTypes: [
        {
          name: "video_url",
          description: "Single video URL to process",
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
          name: "video_metadata",
          description: "Metadata about the downloaded video",
          type: "object",
          jsonSchema: null,
        },
      ],
      configFields: [],
      category: "Media",
    },
    {
      type: "source" as NodeType,
      name: "video_open",
      description: "Loads video from local file",
      inputTypes: [
        {
          name: "file_path",
          description: "Path to local video file",
          type: "string",
          jsonSchema: null,
        },
      ],
      outputTypes: [
        {
          name: "video_path",
          description: "Path to the video file",
          type: "string",
          jsonSchema: null,
        },
        {
          name: "video_metadata",
          description: "Metadata about the video file",
          type: "object",
          jsonSchema: null,
        },
      ],
      configFields: [],
      category: "Media",
    },
    {
      type: "source" as NodeType,
      name: "web_scrape",
      description: "Scrapes content from a web page",
      inputTypes: [
        {
          name: "url",
          description: "URL of a webpage to process",
          type: "string",
          jsonSchema: null,
        },
      ],
      outputTypes: [
        {
          name: "metadata",
          description: "Metadata about the scraped webpage",
          type: "object",
          jsonSchema: null,
        },
        {
          name: "content",
          description: "Processed text content extracted from the webpage",
          type: "string",
          jsonSchema: null,
        },
      ],
      configFields: [],
      category: "Web",
    },
  ] as Plugin[],
};

function WorkflowBuilder() {
  const { project, fitView } = useReactFlow();
  const reactFlowWrapper = useRef<HTMLDivElement>(null);
  const {
    nodes,
    edges,
    selectedNodeId,
    isSmartBuilderActive,
    onNodesChange,
    onEdgesChange,
    addNode,
    addConnection,
    clearWorkflow,
    toggleSmartBuilder,
  } = useWorkflowStore((state) => ({
    nodes: state.nodes,
    edges: state.edges,
    selectedNodeId: state.selectedNodeId,
    isSmartBuilderActive: state.isSmartBuilderActive,
    onNodesChange: state.onNodesChange,
    onEdgesChange: state.onEdgesChange,
    addNode: state.addNode,
    addConnection: state.addConnection,
    clearWorkflow: state.clearWorkflow,
    toggleSmartBuilder: state.toggleSmartBuilder,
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
      (output) => output.name === sourceHandle
    );
    const targetInput = targetNode.data.inputTypes.find(
      (input) => input.name === targetHandle
    );

    if (!sourceOutput || !targetInput) return false;

    if (canConnectTypes(sourceOutput, targetInput)) {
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
      const plugin: Plugin = JSON.parse(
        event.dataTransfer.getData("application/reactflow")
      );

      const position = project({
        x: event.clientX - reactFlowBounds.left,
        y: event.clientY - reactFlowBounds.top,
      });

      if (plugin.type === NodeType.Source) {
        position.x = 50;
      }

      // --- Create the new node ---
      const newNodeId = `${plugin.type}-${plugin.name}-${Date.now()}`;
      addNode(plugin, position);
      // Acknowledging the limitation: We assume the node added uses an ID similar enough to newNodeId
      // or is the last node added. A better `addNode` return value is needed for robustness.

      // --- Smart Builder Auto-Connect (Requires previous node) ---
      const currentStoreState = useWorkflowStore.getState();
      const activeSmartBuilder = currentStoreState.isSmartBuilderActive;
      const previouslySelectedNodeId = currentStoreState.selectedNodeId;
      const currentNodes = currentStoreState.nodes;

      const actualTargetNode =
        currentNodes.find((n) => n.id === newNodeId) ??
        currentNodes[currentNodes.length - 1];

      // --- Smart Builder Auto-Connect (Requires previous node) ---
      if (activeSmartBuilder && previouslySelectedNodeId && actualTargetNode) {
        const sourceNode = currentNodes.find(
          (n) => n.id === previouslySelectedNodeId
        );
        // Ensure source and target are valid and different before trying to connect
        if (sourceNode && sourceNode.id !== actualTargetNode.id) {
          let connectionMade = false;
          for (const output of sourceNode.data.outputTypes) {
            for (const input of actualTargetNode.data.inputTypes) {
              if (canConnectTypes(output, input)) {
                const sourceHandle = `output-${output.name}`;
                const targetHandle = `input-${input.name}`;
                const connectionParams: Connection = {
                  source: sourceNode.id,
                  target: actualTargetNode.id,
                  sourceHandle,
                  targetHandle,
                };

                if (isValidConnection(connectionParams)) {
                  const newEdge: Edge = {
                    id: `${sourceNode.id}-${sourceHandle}-${actualTargetNode.id}-${targetHandle}`,
                    source: sourceNode.id,
                    target: actualTargetNode.id,
                    sourceHandle,
                    targetHandle,
                    type: "smoothstep",
                    animated: true,
                    label: output.name,
                    style: {
                      strokeWidth: 2,
                      stroke:
                        NODE_COLORS[sourceNode.data.type as NodeType] || "#888",
                    },
                  };
                  console.log("[Smart Builder] Auto-connecting:", newEdge);
                  addConnection(newEdge);
                  connectionMade = true;
                  break;
                }
              }
            }
            if (connectionMade) break;
          }
        }
      }
      // --- End Smart Builder Auto-Connect ---

      // --- Smart Builder Auto-Select (Runs if SB is active and node exists) ---
      if (activeSmartBuilder && actualTargetNode) {
        const changes: NodeChange[] = [];
        // Deselect previous node ONLY if it's different from the new node
        if (
          previouslySelectedNodeId &&
          previouslySelectedNodeId !== actualTargetNode.id
        ) {
          changes.push({
            type: "select",
            id: previouslySelectedNodeId,
            selected: false,
          });
        }
        // Select the new node (even if it's the same as the previous one, ensures it's selected)
        changes.push({
          type: "select",
          id: actualTargetNode.id,
          selected: true,
        });

        console.log("[Smart Builder] Applying selection changes:", changes);
        if (changes.length > 0) {
          onNodesChange(changes);
        }
      }
      // --- End Smart Builder Auto-Select ---

      // Fit view after node is potentially connected and selected
      setTimeout(() => {
        fitView({ padding: 0.2 });
      }, 50);
    },
    [
      project,
      fitView,
      addNode, // Need addNode from store
      addConnection, // Need addConnection from store
      onNodesChange, // Need onNodesChange from store
      isValidConnection, // Need isValidConnection callback
      // isSmartBuilderActive, selectedNodeId, nodes are accessed via getState() inside
    ]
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
      const sourceHandleName =
        params.sourceHandle?.replace("output-", "") || "";

      const newConnection: Edge = {
        id: `${params.source}-${params.sourceHandle}-${params.target}-${params.targetHandle}`,
        source: params.source,
        target: params.target,
        sourceHandle: params.sourceHandle,
        targetHandle: params.targetHandle,
        type: "smoothstep",
        animated: true,
        label: sourceHandleName, // Use the cleaned handle name for the label
        style: {
          strokeWidth: 2,
          stroke: NODE_COLORS[sourceType as NodeType] || "#888",
        },
      };

      addConnection(newConnection);
    },
    [addConnection, isValidConnection] // Dependencies for onConnect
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

  const handleClearWorkflow = useCallback(() => {
    if (nodes.length === 0 && edges.length === 0) {
      alert("Workflow is already empty.");
      return;
    }
    if (
      window.confirm(
        "Are you sure you want to clear the entire workflow? This action cannot be undone."
      )
    ) {
      clearWorkflow();
      console.log("Workflow cleared by user.");
    }
  }, [nodes.length, edges.length, clearWorkflow]);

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
      <PluginPanel
        plugins={pluginData.plugins}
        isSmartBuilderActive={isSmartBuilderActive}
        selectedNode={nodes.find((node) => node.id === selectedNodeId)}
      />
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
            {/* Smart Builder Toggle */}
            <div className="flex items-center mt-4 mb-2">
              <input
                type="checkbox"
                id="smart-builder-toggle"
                checked={isSmartBuilderActive}
                onChange={toggleSmartBuilder}
                className="w-4 h-4 text-indigo-600 border-gray-300 rounded focus:ring-indigo-500"
              />
              <label
                htmlFor="smart-builder-toggle"
                className="block ml-2 text-sm font-medium text-gray-900"
              >
                Smart Builder
              </label>
            </div>
            {/* End Smart Builder Toggle */}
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
              {(nodes.length > 0 || edges.length > 0) && (
                <button
                  onClick={handleClearWorkflow}
                  className="inline-flex justify-center w-full px-4 py-2 mt-2 text-sm font-medium text-red-700 bg-white border border-red-300 rounded-md shadow-sm hover:bg-red-50 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-red-500"
                >
                  Clear Workflow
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
