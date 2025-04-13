/**
 * Reads the content of a file selected by the user.
 */
export function readFileContent(file: File): Promise<string> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = (event) => {
      if (event.target && typeof event.target.result === "string") {
        resolve(event.target.result);
      } else {
        reject(new Error("Failed to read file content."));
      }
    };
    reader.onerror = (error) => {
      reject(new Error(`File reading error: ${error}`));
    };
    reader.readAsText(file);
  });
}

/**
 * Triggers a browser download for the given YAML string.
 */
export function saveYamlFile(
  yamlString: string,
  filename: string = "workflow.yaml"
) {
  const blob = new Blob([yamlString], { type: "text/yaml;charset=utf-8;" });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.setAttribute("href", url);
  link.setAttribute("download", filename);
  link.style.visibility = "hidden";
  document.body.appendChild(link);
  link.click();
  document.body.removeChild(link);
  URL.revokeObjectURL(url); // Clean up
}
