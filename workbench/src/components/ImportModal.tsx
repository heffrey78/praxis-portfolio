import React, { useState, useRef, useCallback } from "react";
import { useWorkflowStore } from "../store/workflowStore";
import { parseAndValidateYaml } from "../utils/yamlParser";
import { convertYamlToReactFlow } from "../utils/workflowConverter";
import { layoutWorkflow } from "../utils/graphLayout";
import { readFileContent } from "../utils/fileUtils";
import { Plugin } from "../types";
import { useReactFlow } from "reactflow";

interface ImportModalProps {
  isOpen: boolean;
  onClose: () => void;
  availablePlugins: Plugin[]; // Pass available plugins for conversion
}

export const ImportModal: React.FC<ImportModalProps> = ({
  isOpen,
  onClose,
  availablePlugins,
}) => {
  const [yamlInput, setYamlInput] = useState<string>("");
  const [error, setError] = useState<string | null>(null);
  const [isLoading, setIsLoading] = useState<boolean>(false);
  const setWorkflow = useWorkflowStore((state) => state.setWorkflow);
  const fileInputRef = useRef<HTMLInputElement>(null);
  const { fitView } = useReactFlow();

  const handleFileChange = async (
    event: React.ChangeEvent<HTMLInputElement>
  ) => {
    const file = event.target.files?.[0];
    if (file) {
      setError(null);
      setIsLoading(true);
      try {
        const content = await readFileContent(file);
        setYamlInput(content);
      } catch (err: unknown) {
        let message = "Error reading file.";
        if (err instanceof Error) {
          message = `Error reading file: ${err.message}`;
        } else if (typeof err === "string") {
          message = `Error reading file: ${err}`;
        }
        setError(message);
        setYamlInput(""); // Clear input on file read error
      } finally {
        setIsLoading(false);
      }
    }
    // Reset file input value so the same file can be selected again
    if (event.target) {
      event.target.value = "";
    }
  };

  const handleImport = useCallback(async () => {
    if (!yamlInput) {
      setError("Please paste YAML content or select a file.");
      return;
    }
    setError(null);
    setIsLoading(true);

    try {
      // 1. Parse YAML
      const parsedYaml = parseAndValidateYaml(yamlInput);

      // 2. Convert to React Flow elements
      const { nodes: rawNodes, edges } = convertYamlToReactFlow(
        parsedYaml,
        availablePlugins
      );
      if (rawNodes.length === 0 && parsedYaml.steps.length > 0) {
        throw new Error(
          "Conversion resulted in zero nodes, check plugin names in YAML."
        );
      }

      // 3. Layout nodes
      const nodes = layoutWorkflow(rawNodes, edges);

      // 4. Update store
      setWorkflow({
        nodes,
        edges,
        id: parsedYaml.id,
        name: parsedYaml.name,
        description: parsedYaml.description,
      });

      // 5. Fit view and close
      setTimeout(() => fitView({ padding: 0.1, duration: 300 }), 50); // Delay fitView slightly
      onClose(); // Close modal on success
      setYamlInput(""); // Clear input after successful import
    } catch (err: unknown) {
      console.error("Import Error:", err);
      let message = "Import failed.";
      if (err instanceof Error) {
        message = `Import failed: ${err.message}`;
      } else if (typeof err === "string") {
        message = `Import failed: ${err}`;
      }
      setError(message);
    } finally {
      setIsLoading(false);
    }
  }, [yamlInput, availablePlugins, setWorkflow, onClose, fitView]);

  const triggerFileSelect = () => {
    fileInputRef.current?.click();
  };

  if (!isOpen) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black bg-opacity-50 backdrop-blur-sm">
      <div className="bg-white rounded-lg shadow-xl p-6 w-full max-w-2xl relative">
        <button
          onClick={onClose}
          className="absolute top-3 right-3 text-gray-500 hover:text-gray-800 text-2xl"
          aria-label="Close modal"
        >
          &times;
        </button>
        <h2 className="text-xl font-semibold mb-4 text-gray-800">
          Import Workflow from YAML
        </h2>

        {error && (
          <div
            className="bg-red-100 border border-red-400 text-red-700 px-4 py-3 rounded relative mb-4"
            role="alert"
          >
            <strong className="font-bold">Error:</strong>
            <span className="block sm:inline ml-2">{error}</span>
          </div>
        )}

        <div className="mb-4">
          <label
            htmlFor="yaml-textarea"
            className="block text-sm font-medium text-gray-700 mb-1"
          >
            Paste YAML here:
          </label>
          <textarea
            id="yaml-textarea"
            rows={10}
            className="block w-full px-3 py-2 border border-gray-300 rounded-md shadow-sm focus:outline-none focus:ring-indigo-500 focus:border-indigo-500 sm:text-sm font-mono"
            placeholder="id: my_workflow\nname: My Workflow\ndescription: ...\nsteps:\n  - name: ..."
            value={yamlInput}
            onChange={(e) => {
              setYamlInput(e.target.value);
              setError(null); // Clear error when user types
            }}
            disabled={isLoading}
          />
        </div>

        <div className="text-center my-2 text-sm text-gray-500">OR</div>

        <div className="mb-4">
          <input
            type="file"
            accept=".yaml,.yml"
            ref={fileInputRef}
            onChange={handleFileChange}
            className="hidden"
            disabled={isLoading}
          />
          <button
            onClick={triggerFileSelect}
            className="w-full inline-flex justify-center py-2 px-4 border border-gray-300 rounded-md shadow-sm bg-white text-sm font-medium text-gray-700 hover:bg-gray-50 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-indigo-500 disabled:opacity-50"
            disabled={isLoading}
          >
            {isLoading && !yamlInput
              ? "Reading File..."
              : "Browse for YAML File"}
          </button>
        </div>

        <div className="mt-6 flex justify-end space-x-3">
          <button
            type="button"
            onClick={onClose}
            className="px-4 py-2 text-sm font-medium text-gray-700 bg-white border border-gray-300 rounded-md shadow-sm hover:bg-gray-50 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-indigo-500"
            disabled={isLoading}
          >
            Cancel
          </button>
          <button
            type="button"
            onClick={handleImport}
            className="inline-flex justify-center px-4 py-2 text-sm font-medium text-white bg-indigo-600 border border-transparent rounded-md shadow-sm hover:bg-indigo-700 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-indigo-500 disabled:opacity-50 disabled:bg-indigo-300"
            disabled={isLoading || !yamlInput}
          >
            {isLoading ? "Importing..." : "Import Workflow"}
          </button>
        </div>
      </div>
    </div>
  );
};
