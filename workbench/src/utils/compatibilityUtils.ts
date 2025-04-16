import { IOType } from "../types";

/**
 * Checks if an output type can connect to an input type based purely on their type strings.
 * This provides a lightweight check suitable for filtering UI elements without
 * needing full node/connection context.
 *
 * @param output The source IOType object.
 * @param input The target IOType object.
 * @returns True if the types are considered compatible, false otherwise.
 */
export function canConnectTypes(output: IOType, input: IOType): boolean {
  if (!output || !input) {
    return false; // Should not happen with valid IOType objects, but safe check
  }

  const outputType = output.type.toLowerCase();
  const inputType = input.type.toLowerCase();

  // Direct match is always valid
  if (outputType === inputType) {
    return true;
  }

  // 'unknown' type acts as a wildcard, accepting or providing any type
  if (inputType === "unknown" || outputType === "unknown") {
    return true;
  }

  // 'any' type (if used, though 'unknown' is preferred) also acts as a wildcard
  if (inputType === "any" || outputType === "any") {
    console.warn(
      `Using 'any' type for ${output.name} or ${input.name}. Prefer 'unknown'.`
    );
    return true;
  }

  // Specific compatibility rules (can be expanded)
  // Example: Allow string output to connect to a generic 'text' input if needed
  // if (outputType === 'string' && inputType === 'text') {
  //   return true;
  // }

  // Add more specific rules here if necessary, e.g., number to string for display

  // If none of the above conditions are met, the types are incompatible
  return false;
}
