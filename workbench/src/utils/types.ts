export interface WorkflowParam {
  name: string;
  required: boolean;
  description: string;
  type: string;
}

export interface WorkflowStep {
  name: string;
  plugin: string;
  depends_on: string[];
  fail_on_error?: boolean; // Optional as per examples
  // We might add config/params mapping here later if needed
}

export interface ParsedWorkflowYaml {
  id: string;
  name: string;
  description: string;
  params?: WorkflowParam[]; // Optional as per examples
  steps: WorkflowStep[];
}
