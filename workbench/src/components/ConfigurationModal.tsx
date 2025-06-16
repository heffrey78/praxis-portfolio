import React, { useState, useEffect } from 'react';
import { Plugin, ConfigField } from '../types';

interface ConfigurationModalProps {
  isOpen: boolean;
  onClose: () => void;
  plugin: Plugin | null;
  onSave: (pluginId: string, configValues: Record<string, unknown>) => void;
  nodeId: string | null;
  onEditAgent?: () => void;
}

export const ConfigurationModal: React.FC<ConfigurationModalProps> = ({
  isOpen,
  onClose,
  plugin,
  onSave,
  nodeId,
  onEditAgent,
}) => {
  const [configValues, setConfigValues] = useState<Record<string, unknown>>({});
  const [error, setError] = useState<string | null>(null);

  console.log('[ConfigurationModal] Props received:', { isOpen, plugin, nodeId });
  if (plugin) {
    console.log('[ConfigurationModal] Plugin data:', JSON.parse(JSON.stringify(plugin)));
    console.log('[ConfigurationModal] Plugin configFields:', plugin.configFields);
  }

  // Initialize form values whenever the plugin changes
  useEffect(() => {
    if (plugin && plugin.configFields) {
      const initialValues: Record<string, unknown> = {};
      plugin.configFields.forEach(field => {
        initialValues[field.name] = field.default !== undefined ? field.default : '';
      });
      setConfigValues(initialValues);
    }
  }, [plugin]);

  // Add ESC key handler
  useEffect(() => {
    const handleEsc = (event: KeyboardEvent) => {
      if (event.key === 'Escape' && isOpen) {
        onClose();
      }
    };

    if (isOpen) {
      document.addEventListener('keydown', handleEsc);
      return () => {
        document.removeEventListener('keydown', handleEsc);
      };
    }
  }, [isOpen, onClose]);

  if (!isOpen || !plugin || !nodeId) return null;

  const handleInputChange = (field: ConfigField, value: unknown) => {
    setConfigValues(prev => ({
      ...prev,
      [field.name]: value,
    }));
    setError(null); // Clear error when user changes input
  };

  const handleSave = () => {
    // Validate required fields
    const missingRequiredFields = plugin.configFields
      .filter(
        field => field.required && (!configValues[field.name] || configValues[field.name] === '')
      )
      .map(field => field.name);

    if (missingRequiredFields.length > 0) {
      setError(`Please fill in the required fields: ${missingRequiredFields.join(', ')}`);
      return;
    }

    // Save configuration
    onSave(nodeId, configValues);
    onClose();
  };

  // Render form field based on type
  const renderField = (field: ConfigField) => {
    const value = configValues[field.name] !== undefined ? configValues[field.name] : '';

    switch (field.type) {
      case 'string':
        return (
          <input
            type="text"
            id={`field-${field.name}`}
            value={value as string}
            onChange={e => handleInputChange(field, e.target.value)}
            className="block w-full px-3 py-2 border border-gray-300 rounded-md shadow-sm focus:outline-none focus:ring-indigo-500 focus:border-indigo-500 sm:text-sm"
          />
        );
      case 'number':
        return (
          <input
            type="number"
            id={`field-${field.name}`}
            value={value as string}
            onChange={e => handleInputChange(field, e.target.value ? Number(e.target.value) : '')}
            className="block w-full px-3 py-2 border border-gray-300 rounded-md shadow-sm focus:outline-none focus:ring-indigo-500 focus:border-indigo-500 sm:text-sm"
          />
        );
      case 'boolean':
        return (
          <input
            type="checkbox"
            id={`field-${field.name}`}
            checked={!!value}
            onChange={e => handleInputChange(field, e.target.checked)}
            className="h-4 w-4 text-indigo-600 focus:ring-indigo-500 border-gray-300 rounded"
          />
        );
      default:
        return (
          <input
            type="text"
            id={`field-${field.name}`}
            value={value as string}
            onChange={e => handleInputChange(field, e.target.value)}
            className="block w-full px-3 py-2 border border-gray-300 rounded-md shadow-sm focus:outline-none focus:ring-indigo-500 focus:border-indigo-500 sm:text-sm"
          />
        );
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black bg-opacity-50 backdrop-blur-sm">
      <div className="bg-white rounded-lg shadow-xl p-6 w-full max-w-lg relative">
        <button
          onClick={onClose}
          className="absolute top-3 right-3 text-gray-500 hover:text-gray-800 text-2xl"
          aria-label="Close modal"
        >
          &times;
        </button>
        <h2 className="text-xl font-semibold mb-4 text-gray-800">Configure {plugin.name}</h2>

        {error && (
          <div
            className="bg-red-100 border border-red-400 text-red-700 px-4 py-3 rounded relative mb-4"
            role="alert"
          >
            <strong className="font-bold">Error:</strong>
            <span className="block sm:inline ml-2">{error}</span>
          </div>
        )}

        {/* DEBUGGING LOG BEFORE THE CHECK */}
        {(() => {
          if (plugin) {
            console.log(
              '[ConfigurationModal] Checking plugin.configFields.length. configFields:',
              plugin.configFields,
              'Length:',
              plugin.configFields?.length
            );
          }
          return null; // Ensure it's a valid ReactNode
        })()}

        {plugin.configFields.length === 0 ? (
          <p className="text-gray-500 italic">This plugin has no configurable options.</p>
        ) : (
          <div className="space-y-4">
            {plugin.configFields.map(field => (
              <div key={field.name}>
                <label
                  htmlFor={`field-${field.name}`}
                  className="block text-sm font-medium text-gray-700 mb-1"
                >
                  {field.name} {field.required && <span className="text-red-500">*</span>}
                </label>
                {renderField(field)}
                {field.description && (
                  <p className="mt-1 text-xs text-gray-500">{field.description}</p>
                )}
              </div>
            ))}
          </div>
        )}

        <div className="mt-6 flex justify-end space-x-3">
          {onEditAgent && (
            <button
              type="button"
              onClick={onEditAgent}
              className="mr-auto px-4 py-2 text-sm font-medium text-blue-700 bg-blue-100 border border-blue-300 rounded-md shadow-sm hover:bg-blue-200 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-blue-500"
            >
              Edit Agent in Agent Mode
            </button>
          )}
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
