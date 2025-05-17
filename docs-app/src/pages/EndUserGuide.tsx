export default function EndUserGuide() {
  return (
    <div className="space-y-4">
      <h2 className="text-xl font-semibold">Running Pipelines</h2>
      <p>
        Use the CLI to list available pipelines:
      </p>
      <pre className="bg-gray-100 p-2 rounded">
        <code>praxis pipeline list</code>
      </pre>
      <p>
        Show details for any pipeline:
      </p>
      <pre className="bg-gray-100 p-2 rounded">
        <code>praxis pipeline show &lt;pipeline-id&gt;</code>
      </pre>
      <p>
        Execute a pipeline with parameters:
      </p>
      <pre className="bg-gray-100 p-2 rounded">
        <code>praxis pipeline run &lt;pipeline-id&gt; --param key=value</code>
      </pre>
      <p>
        Refer to <code>backend/README.md</code> for the full list of pipelines and usage examples.
      </p>
    </div>
  );
}
