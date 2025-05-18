import * as yaml from 'js-yaml';
import { ParsedWorkflowYaml } from './types';

export function parseAndValidateYaml(yamlString: string): ParsedWorkflowYaml {
  try {
    const doc = yaml.load(yamlString);

    if (typeof doc !== 'object' || doc === null) {
      throw new Error('Invalid YAML structure: Root must be an object.');
    }

    const workflow = doc as Partial<ParsedWorkflowYaml>;

    if (!workflow.id || typeof workflow.id !== 'string') {
      throw new Error('Invalid YAML: Missing or invalid `id` (string).');
    }
    if (!workflow.name || typeof workflow.name !== 'string') {
      throw new Error('Invalid YAML: Missing or invalid `name` (string).');
    }
    if (!workflow.description || typeof workflow.description !== 'string') {
      throw new Error('Invalid YAML: Missing or invalid `description` (string).');
    }
    if (!Array.isArray(workflow.steps)) {
      throw new Error('Invalid YAML: Missing or invalid `steps` (array).');
    }

    // Validate individual steps (basic check)
    workflow.steps.forEach((step: unknown, index: number) => {
      if (typeof step !== 'object' || step === null) {
        throw new Error(`Invalid YAML: Step at index ${index} is not an object.`);
      }
      const stepObj = step as {
        name?: unknown;
        plugin?: unknown;
        depends_on?: unknown;
      };

      if (!stepObj.name || typeof stepObj.name !== 'string') {
        throw new Error(
          `Invalid YAML: Step "${stepObj.name || index}" missing or invalid 'name' (string).`
        );
      }
      if (!stepObj.plugin || typeof stepObj.plugin !== 'string') {
        throw new Error(
          `Invalid YAML: Step "${stepObj.name}" missing or invalid 'plugin' (string).`
        );
      }
      // Make depends_on optional - it's an empty array by default
      if (stepObj.depends_on !== undefined && !Array.isArray(stepObj.depends_on)) {
        throw new Error(
          `Invalid YAML: Step "${stepObj.name}" has invalid 'depends_on' (must be an array).`
        );
      }
      if (Array.isArray(stepObj.depends_on) && stepObj.depends_on.some((dep: unknown) => typeof dep !== 'string')) {
        throw new Error(
          `Invalid YAML: Step "${stepObj.name}" has non-string value in 'depends_on'.`
        );
      }
      
      // Ensure depends_on is initialized if it's missing
      if (stepObj.depends_on === undefined) {
        (stepObj as any).depends_on = [];
      }
    });

    // Basic check for unique step names
    const stepNames = workflow.steps.map(s => (s as { name: string }).name);
    if (new Set(stepNames).size !== stepNames.length) {
      console.warn(
        'YAML Warning: Duplicate step names detected. Ensure names are unique for correct dependency mapping.'
      );
      // Allow proceeding but warn
    }

    return workflow as ParsedWorkflowYaml;
  } catch (e: unknown) {
    console.error('YAML Parsing Error:', e);
    let message = 'Failed to parse YAML.';
    if (e instanceof Error) {
      message = `Failed to parse YAML: ${e.message}`;
    } else if (typeof e === 'string') {
      message = `Failed to parse YAML: ${e}`;
    }
    throw new Error(message);
  }
}
