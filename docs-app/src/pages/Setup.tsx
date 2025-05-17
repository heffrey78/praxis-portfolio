export default function Setup() {
  return (
    <div className="space-y-4">
      <h2 className="text-xl font-semibold">Backend Setup</h2>
      <p>
        The backend uses PDM or Poetry for dependency management. Install the CLI in development mode:
      </p>
      <pre className="bg-gray-100 p-2 rounded">
        <code>pdm install --dev</code>
      </pre>
      <p>
        You can run backend commands using PDM:
      </p>
      <pre className="bg-gray-100 p-2 rounded">
        <code>pdm run praxis --help</code>
      </pre>
      <p>
        For more details see the README in <code>backend/README.md</code>.
      </p>
    </div>
  );
}
