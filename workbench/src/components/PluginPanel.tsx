import React, { useMemo, useState } from "react";
import { Plugin, NODE_COLORS, NodeType, PluginNode } from "../types";
import { canConnectTypes } from "../utils/compatibilityUtils";

interface PluginPanelProps {
  plugins: Plugin[];
  isSmartBuilderActive: boolean;
  selectedNode: PluginNode | null | undefined;
  isLoading?: boolean;
  error?: string | null;
}

export const PluginPanel: React.FC<PluginPanelProps> = ({
  plugins,
  isSmartBuilderActive,
  selectedNode,
  isLoading,
  error,
}) => {
  const [searchTerm, setSearchTerm] = useState("");
  const [selectedCategory, setSelectedCategory] = useState<string | null>(null);
  const [selectedPluginType, setSelectedPluginType] = useState<NodeType | null>(
    null
  );

  // Get unique categories from plugins
  const allCategories = [
    ...new Set(plugins.map((plugin) => plugin.category || "Uncategorized")),
  ];

  // Get unique plugin types
  const pluginTypes = [...new Set(plugins.map((plugin) => plugin.type))];

  // Filter plugins based on combined logic
  const filteredPlugins = useMemo(() => {
    let currentPlugins = plugins; // Start with all plugins

    // 1. Apply Smart Builder Filter (if active)
    if (isSmartBuilderActive) {
      if (!selectedNode) {
        // Show only Source nodes
        currentPlugins = currentPlugins.filter(
          (plugin) => plugin.type === NodeType.Source
        );
      } else {
        // Filter based on compatibility with selected node
        const selectedNodeOutputs = selectedNode.data.outputTypes;
        if (selectedNodeOutputs && selectedNodeOutputs.length > 0) {
          currentPlugins = currentPlugins.filter((plugin) =>
            plugin.inputTypes.some((input) =>
              selectedNodeOutputs.some((output) =>
                canConnectTypes(output, input)
              )
            )
          );
        } else {
          // Selected node has no outputs
          currentPlugins = [];
        }
      }
    }
    // NOTE: We no longer use an 'else' block here.
    // Manual filters are applied *after* Smart Builder (if active).

    // 2. Apply Manual Type Filter (if selected) - applies to the current list
    if (selectedPluginType !== null) {
      currentPlugins = currentPlugins.filter(
        (plugin) => plugin.type === selectedPluginType
      );
    }

    // 3. Apply Manual Category Filter (if selected) - applies to the current list
    if (selectedCategory !== null) {
      currentPlugins = currentPlugins.filter(
        (plugin) => plugin.category === selectedCategory
      );
    }

    // 4. Apply Search Term Filter (to the result of previous steps)
    if (searchTerm) {
      const lowerCaseSearchTerm = searchTerm.toLowerCase();
      currentPlugins = currentPlugins.filter(
        (plugin) =>
          plugin.name.toLowerCase().includes(lowerCaseSearchTerm) ||
          plugin.description.toLowerCase().includes(lowerCaseSearchTerm) ||
          plugin.category?.toLowerCase().includes(lowerCaseSearchTerm) // Optional chaining for category
      );
    }

    return currentPlugins;
  }, [
    plugins,
    searchTerm,
    isSmartBuilderActive,
    selectedNode,
    selectedPluginType,
    selectedCategory,
  ]);

  // Group plugins by category
  const pluginsByCategory = filteredPlugins.reduce((acc, plugin) => {
    const category = plugin.category || "Uncategorized";
    if (!acc[category]) {
      acc[category] = [];
    }
    acc[category].push(plugin);
    return acc;
  }, {} as Record<string, Plugin[]>);

  // Render a plugin card with proper styling
  const renderPluginCard = (plugin: Plugin) => {
    const color = NODE_COLORS[plugin.type as NodeType] || "#78909C";

    // Custom styling based on type
    const getBorderStyle = (type: NodeType) => {
      switch (type) {
        case "source":
          return "border-l-4 rounded-l-md";
        case "transform":
          return "border-t-4 rounded-md";
        case "interaction":
          return "border-t-4 rounded-full";
        case "flow-conditional":
          return "border-t-4 rounded-md";
        case "flow-loop":
          return "border-t-4 rounded-md";
        case "composite":
          return "border-t-4 rounded-t-md";
        default:
          return "border-t-4 rounded-md";
      }
    };

    return (
      <div
        key={plugin.name}
        draggable
        onDragStart={(e) => {
          e.dataTransfer.setData(
            "application/reactflow",
            JSON.stringify(plugin)
          );
        }}
        className={`
          p-3 cursor-move transition-all
          bg-white hover:shadow-md mb-2
          ${getBorderStyle(plugin.type as NodeType)}
        `}
        style={{
          borderLeftColor: plugin.type === "source" ? color : "transparent",
          borderTopColor: plugin.type !== "source" ? color : "transparent",
        }}
      >
        <div className="flex items-center gap-2 mb-1">
          <div
            className="text-sm font-medium text-gray-800 truncate"
            title={plugin.name}
          >
            {plugin.name}
          </div>
        </div>

        {plugin.description && (
          <div
            className="mt-1 text-xs text-gray-500 line-clamp-2"
            title={plugin.description}
          >
            {plugin.description}
          </div>
        )}

        <div className="flex flex-wrap gap-2 mt-2">
          {plugin.inputTypes.length > 0 && (
            <span
              className="inline-flex items-center text-xs bg-gray-50 rounded px-1.5 py-0.5 border border-gray-200 cursor-default"
              title={`Inputs:\n${plugin.inputTypes
                .map((input) => `- ${input.name} (${input.type})`)
                .join("\n")}`}
            >
              <span className="uppercase text-[10px] font-medium">IN:</span>
              &nbsp;{plugin.inputTypes.length}
            </span>
          )}

          {plugin.outputTypes.length > 0 && (
            <span
              className="inline-flex items-center text-xs bg-gray-50 rounded px-1.5 py-0.5 border border-gray-200 cursor-default"
              title={`Outputs:\n${plugin.outputTypes
                .map((output) => `- ${output.name} (${output.type})`)
                .join("\n")}`}
            >
              <span className="uppercase text-[10px] font-medium">OUT:</span>
              &nbsp;{plugin.outputTypes.length}
            </span>
          )}

          <span
            className="inline-flex items-center text-xs rounded px-1.5 py-0.5 ml-auto"
            style={{ backgroundColor: `${color}20`, color }}
          >
            {plugin.type.replace("flow-", "")}
          </span>
        </div>
      </div>
    );
  };

  return (
    <div className="flex flex-col h-full bg-white border-r border-gray-200 shadow-sm w-72">
      {/* Header */}
      <div className="p-4 border-b border-gray-200">
        <h2 className="mb-4 text-lg font-bold text-gray-800">Plugin Toolbox</h2>

        {/* Search box */}
        <div className="relative mb-3">
          <div className="absolute inset-y-0 left-0 flex items-center pl-3 pointer-events-none">
            <svg
              className="w-4 h-4 text-gray-400"
              viewBox="0 0 20 20"
              fill="currentColor"
            >
              <path
                fillRule="evenodd"
                d="M8 4a4 4 0 100 8 4 4 0 000-8zM2 8a6 6 0 1110.89 3.476l4.817 4.817a1 1 0 01-1.414 1.414l-4.816-4.816A6 6 0 012 8z"
                clipRule="evenodd"
              />
            </svg>
          </div>
          <input
            type="text"
            placeholder="Search plugins..."
            className="w-full py-2 pl-10 pr-3 text-sm border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-blue-500"
            value={searchTerm}
            onChange={(e) => setSearchTerm(e.target.value)}
          />
        </div>

        {/* Plugin type filters */}
        <div className="mb-2">
          <div className="mb-1 text-xs font-medium text-gray-700">
            Filter by Type:
          </div>
          <div className="flex flex-wrap gap-1">
            <button
              onClick={() => setSelectedPluginType(null)}
              className={`px-2 py-1 text-xs rounded-md transition-colors ${
                selectedPluginType === null
                  ? "bg-gray-800 text-white"
                  : "bg-gray-100 text-gray-600 hover:bg-gray-200"
              }`}
            >
              All
            </button>
            {pluginTypes.map((type) => {
              const color = NODE_COLORS[type as NodeType] || "#78909C";

              return (
                <button
                  key={type}
                  onClick={() =>
                    setSelectedPluginType(
                      type === selectedPluginType ? null : (type as NodeType)
                    )
                  }
                  className={`px-2 py-1 text-xs rounded-md transition-colors flex items-center gap-1`}
                  style={{
                    backgroundColor:
                      selectedPluginType === type ? "#1f2937" : `${color}20`,
                    color: selectedPluginType === type ? "white" : color,
                  }}
                >
                  <span className="capitalize">
                    {type.replace("flow-", "")}
                  </span>
                </button>
              );
            })}
          </div>
        </div>

        {/* Category filters */}
        <div>
          <div className="mb-1 text-xs font-medium text-gray-700">
            Filter by Category:
          </div>
          <div className="flex flex-wrap gap-1">
            <button
              onClick={() => setSelectedCategory(null)}
              className={`px-2 py-1 text-xs rounded-md transition-colors ${
                selectedCategory === null
                  ? "bg-gray-800 text-white"
                  : "bg-gray-100 text-gray-600 hover:bg-gray-200"
              }`}
            >
              All
            </button>
            {allCategories.map((category) => (
              <button
                key={category}
                onClick={() =>
                  setSelectedCategory(
                    category === selectedCategory ? null : category
                  )
                }
                className={`px-2 py-1 text-xs rounded-md transition-colors ${
                  selectedCategory === category
                    ? "bg-gray-800 text-white"
                    : "bg-gray-100 text-gray-600 hover:bg-gray-200"
                }`}
              >
                {category}
              </button>
            ))}
          </div>
        </div>
      </div>

      {/* Plugin list content */}
      <div className="flex-grow overflow-y-auto">
        {/* Loading State */}
        {isLoading && (
          <div className="flex items-center justify-center h-full p-4">
            <div className="text-center text-gray-500">
              <svg
                className="w-8 h-8 mx-auto mb-2 text-gray-400 animate-spin"
                xmlns="http://www.w3.org/2000/svg"
                fill="none"
                viewBox="0 0 24 24"
              >
                <circle
                  className="opacity-25"
                  cx="12"
                  cy="12"
                  r="10"
                  stroke="currentColor"
                  strokeWidth="4"
                ></circle>
                <path
                  className="opacity-75"
                  fill="currentColor"
                  d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"
                ></path>
              </svg>
              Loading Plugins...
            </div>
          </div>
        )}

        {/* Error State */}
        {!isLoading && error && (
          <div className="p-4 m-4 text-sm text-red-700 bg-red-100 border border-red-400 rounded">
            <p className="font-semibold">Error loading plugins:</p>
            <p>{error}</p>
          </div>
        )}

        {/* Plugin List (when not loading and no error) */}
        {!isLoading &&
          !error &&
          Object.entries(pluginsByCategory).length > 0 &&
          Object.entries(pluginsByCategory).map(
            ([category, pluginsInCategory]) => (
              <div key={category} className="p-3 border-b border-gray-100">
                <div className="flex items-center gap-1 mb-2">
                  <h3 className="text-sm font-medium text-gray-700">
                    {category}
                  </h3>
                  <span className="ml-auto text-xs rounded-full px-2 py-0.5 bg-gray-100">
                    {pluginsInCategory.length}
                  </span>
                </div>
                <div className="space-y-2">
                  {pluginsInCategory.map(renderPluginCard)}
                </div>
              </div>
            )
          )}

        {/* Empty State (when not loading, no error, and no matching plugins) */}
        {!isLoading &&
          !error &&
          Object.keys(pluginsByCategory).length === 0 && (
            <div className="flex flex-col items-center justify-center h-32 p-6 text-center text-gray-500">
              <svg
                className="w-8 h-8 mb-2 text-gray-300"
                fill="none"
                viewBox="0 0 24 24"
                stroke="currentColor"
              >
                <path
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  strokeWidth={1.5}
                  d="M9.172 16.172a4 4 0 015.656 0M9 10h.01M15 10h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z"
                />
              </svg>
              {searchTerm || selectedCategory || selectedPluginType ? (
                <>
                  <div className="text-sm">No plugins match your filters</div>
                  <button
                    onClick={() => {
                      setSearchTerm("");
                      setSelectedCategory(null);
                      setSelectedPluginType(null);
                    }}
                    className="mt-1 text-xs text-blue-500 hover:underline"
                  >
                    Clear all filters
                  </button>
                </>
              ) : (
                <div className="text-sm">No plugins available</div>
              )}
            </div>
          )}
      </div>

      {/* Footer */}
      <div className="p-3 border-t border-gray-200 bg-gray-50">
        <div className="text-xs text-center text-gray-500">
          Drag plugins onto the canvas to build your workflow
        </div>
      </div>
    </div>
  );
};

