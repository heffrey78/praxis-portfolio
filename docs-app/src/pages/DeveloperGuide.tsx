export default function DeveloperGuide() {
  return (
    <div className="space-y-4">
      <h2 className="text-xl font-semibold">Development Overview</h2>
      <p>
        The backend orchestrates pipelines defined in YAML files. Entry point commands live under <code>backend/src/cli</code>.
      </p>
      <p>
        Plugins provide source and transform capabilities. See <code>backend/docs/development.md</code> for details on extending the system and recommended architectural patterns.
      </p>
      <p>
        Key questions answered in the docs include the entry point &amp; control flow, core domain models, integration points, critical paths, and overall code organization.
      </p>
    </div>
  );
}
