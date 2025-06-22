# Shell Command Plugin

> Execute shell commands safely within your Praxis pipelines with built-in security, timeout control, output parsing, and full shell features.

## 🚀 Quick Start

### Command Line

```bash
# Execute a simple command
pdm run praxis plugin run shell_command \
  --config '{"command": "echo Hello World"}'

# Use pipes and shell features
pdm run praxis plugin run shell_command \
  --config '{"command": "echo hello | tr a-z A-Z"}'

# Get system info with custom timeout
pdm run praxis plugin run shell_command \
  --config '{"command": "uname -a", "timeout": 10}'

# Execute with JSON parsing
pdm run praxis plugin run shell_command \
  --config '{"command": "cat package.json", "parse_mode": "json", "working_dir": "./frontend"}'

# Using a config file (recommended for complex commands)
echo '{"command": "ls -la | grep -E \"\\.py$\""}' > shell-config.json
pdm run praxis plugin run shell_command --config shell-config.json

# Advanced CLI Examples

# Using jq to process JSON
pdm run praxis plugin run shell_command \
  --config '{"command": "curl -s https://api.github.com/users/github | jq .public_repos"}'

# Alternative: Use a config file for complex commands
cat > jq-example.json << 'EOF'
{
  "command": "echo '{\"users\": [{\"name\": \"Alice\", \"age\": 30}]}' | jq '.users[0].name'",
  "parse_mode": "text"
}
EOF
pdm run praxis plugin run shell_command --config jq-example.json

# Using environment variables
pdm run praxis plugin run shell_command \
  --config '{"command": "echo Current user: $USER", "env": {"CUSTOM": "value"}}'

# kubectl example
pdm run praxis plugin run shell_command \
  --config '{"command": "kubectl get pods -n production -o json", "parse_mode": "json"}'
```

### In a Pipeline

```yaml
name: quick-example
steps:
  - name: greet
    plugin: shell_command  # Note: use underscore in pipelines
    config:
      command: "echo 'Hello from pipeline!' | cowsay"
```

## 🎯 What Can You Do With It?

The shell command plugin is perfect for:

- **Build Scripts** - Run npm, make, gradle, etc.
- **System Monitoring** - Collect metrics, check disk space
- **Container Operations** - Build and manage Docker images
- **Git Automation** - Commit, push, tag releases
- **Data Processing** - Run Python/R scripts, ETL jobs
- **API Interactions** - Use curl, wget for webhooks
- **File Operations** - Archive, compress, transfer files
- **JSON Processing** - Use jq for complex JSON transformations
- **Text Processing** - awk, sed, grep for log analysis
- **DevOps Tasks** - Kubernetes operations, cloud CLI commands

## 💪 Key Features

### Shell Mode (Default)

Commands run through a shell by default, giving you access to:
- **Pipes**: `ls | grep test | wc -l`
- **Redirects**: `echo "data" > output.txt`
- **Wildcards**: `rm *.tmp`
- **Environment variables**: `echo $HOME`
- **Multiple commands**: `cd /app && npm test`

```yaml
# All shell features work out of the box
- name: process_logs
  plugin: shell_command
  config:
    command: 'find . -name "*.log" -mtime +7 | xargs gzip'
    working_dir: "/var/log"
```

### Direct Execution Mode

For simple commands that don't need shell features, disable shell mode for slightly better performance:

```yaml
- name: simple_echo
  plugin: shell_command
  config:
    command: "echo Hello"
    shell_mode: false  # Direct execution
```

### Platform-Specific Shells

```yaml
# Windows PowerShell
- name: windows_task
  plugin: shell_command
  config:
    command: "Get-Process | Where-Object {$_.CPU -gt 100}"
    shell: "powershell"  # Explicit shell selection

# Unix shell with specific arguments
- name: debug_script
  plugin: shell_command
  config:
    command: "./deploy.sh"
    shell: "bash"
    shell_args: ["-x", "-e"]  # Debug mode, exit on error
```

### Streaming Output

For long-running commands, enable streaming to read output in chunks:

```yaml
- name: build_project
  plugin: shell_command
  config:
    command: "npm run build"
    stream_output: true
    buffer_size: 16384  # 16KB chunks
```

## 💪 Common Use Cases

### 1. Extract Data from JSON APIs
```bash
# CLI
pdm run praxis plugin run shell_command \
  --config '{"command": "curl -s https://api.github.com/repos/anthropics/anthropic-sdk-python | jq .stargazers_count"}'

# Pipeline
- name: get_repo_stars
  plugin: shell_command
  config:
    command: "curl -s https://api.github.com/repos/{{owner}}/{{repo}} | jq .stargazers_count"
```

### 2. Process Log Files
```yaml
- name: analyze_errors
  plugin: shell_command
  config:
    command: 'grep -i "error" app.log | awk ''{print $1, $2}'' | sort | uniq -c | sort -nr | head -20'
    working_dir: "/var/log"
```

### 3. Generate Reports
```yaml
- name: create_report
  plugin: shell_command
  config:
    command: |
      echo "# Daily Report - $(date)"
      echo "## System Status"
      echo "- Disk Usage: $(df -h / | awk 'NR==2 {print $5}')"
      echo "- Memory: $(free -h | awk 'NR==2 {print $3 "/" $2}')"
      echo "- Load: $(uptime | awk -F'load average:' '{print $2}')"
```

### 4. Kubernetes Operations
```yaml
- name: get_pod_status
  plugin: shell_command
  config:
    command: "kubectl get pods -n {{namespace}} -o json | jq '.items[] | {name: .metadata.name, status: .status.phase}'"
    parse_mode: "json"
```

### 5. File Transformations
```yaml
- name: convert_csv_to_json
  plugin: shell_command
  config:
    command: |
      python -c "
      import csv, json, sys
      reader = csv.DictReader(sys.stdin)
      print(json.dumps(list(reader)))
      " < data.csv
    parse_mode: "json"
```

## 📖 Complete Examples

### Example 1: Full CI/CD Pipeline

Save as `ci-pipeline.yaml`:
```yaml
name: ci-cd-pipeline
description: Build, test, and deploy application

steps:
  # Clean workspace
  - name: clean
    plugin: shell_command
    config:
      command: "rm -rf dist/ coverage/"
      success_exit_codes: [0, 1]  # OK if directories don't exist

  # Install dependencies
  - name: install_deps
    plugin: shell_command
    config:
      command: "npm ci"
      timeout: 600  # 10 minutes

  # Run linter
  - name: lint
    plugin: shell_command
    config:
      command: "npm run lint"
      success_exit_codes: [0, 1]  # 1 = warnings only

  # Run tests with coverage
  - name: test
    plugin: shell_command
    config:
      command: "npm test -- --coverage"
      env:
        NODE_ENV: "test"
        CI: "true"

  # Build application
  - name: build
    plugin: shell_command
    config:
      command: "npm run build"
      env:
        NODE_ENV: "production"

  # Deploy (example with curl)
  - name: deploy_webhook
    plugin: shell_command
    config:
      command: "curl -X POST https://deploy.example.com/webhook"
      timeout: 300
```

Run it:
```bash
pdm run praxis pipeline run ci-cd-pipeline
```

### Example 2: System Health Check

Save as `health-check.yaml`:
```yaml
name: system-health
description: Monitor system resources and alert if needed

steps:
  # Check disk space
  - name: disk_check
    plugin: shell_command
    config:
      command: "df -h | grep -E '^/dev/' | awk '{print $5}' | sed 's/%//g' | sort -n | tail -1"
  
  # Check memory usage
  - name: memory_check
    plugin: shell_command
    config:
      command: "free | grep Mem | awk '{print int($3/$2 * 100)}'"
  
  # Check CPU load
  - name: cpu_check
    plugin: shell_command
    config:
      command: "uptime | awk -F'load average:' '{print $2}' | awk -F, '{print $1}'"
  
  # Create alert if thresholds exceeded
  - name: check_thresholds
    plugin: shell_command
    config:
      command: |
        if [ {{disk_check.stdout}} -gt 90 ] || [ {{memory_check.stdout}} -gt 90 ]; then
          echo "WARNING: High resource usage detected!"
          exit 1
        else
          echo "System resources OK"
        fi
      success_exit_codes: [0, 1]  # Both are valid
```

### Example 3: Docker Build & Push

Save as `docker-build.yaml`:
```yaml
name: docker-workflow
description: Build and push Docker image

parameters:
  - name: image_name
    type: string
    default: "myapp"
  - name: version
    type: string
    default: "latest"

steps:
  # Build image
  - name: docker_build
    plugin: shell_command
    config:
      command: "docker build -t {{image_name}}:{{version}} ."
      timeout: 1800  # 30 minutes

  # Tag for registry
  - name: docker_tag
    plugin: shell_command
    config:
      command: "docker tag {{image_name}}:{{version}} registry.example.com/{{image_name}}:{{version}}"

  # Push to registry
  - name: docker_push
    plugin: shell_command
    config:
      command: "docker push registry.example.com/{{image_name}}:{{version}}"
      timeout: 600
```

Run with parameters:
```bash
pdm run praxis pipeline run docker-workflow \
  --param image_name="my-service" \
  --param version="v1.2.3"
```

### Example 4: Data Processing with JSON Output

Save as `process-data.yaml`:
```yaml
name: data-processor
description: Process data and extract insights

steps:
  # Get data from API
  - name: fetch_data
    plugin: shell_command
    config:
      command: "curl -s https://api.example.com/data"
      parse_mode: "json"
      timeout: 30

  # Process with Python script
  - name: analyze
    plugin: shell_command
    config:
      command: "python analyze.py"
      working_dir: "./scripts"
      env:
        DATA: "{{fetch_data.parsed_data | json}}"
        OUTPUT_FORMAT: "json"
      parse_mode: "json"

  # Save results
  - name: save_results
    plugin: shell_command
    config:
      command: "echo '{{analyze.parsed_data | json}}' > results.json"
```

### Example 5: Advanced Shell Examples

Save as `advanced-processing.yaml`:
```yaml
name: advanced-shell-examples
description: Advanced shell command usage with jq, escaping, and complex processing

steps:
  # Using jq to process JSON
  - name: extract_with_jq
    plugin: shell_command
    config:
      command: 'echo ''{"users": [{"name": "Alice", "age": 30}, {"name": "Bob", "age": 25}]}'' | jq ".users[] | select(.age > 26)"'
      parse_mode: "json"

  # Complex escaping with quotes
  - name: escaped_quotes
    plugin: shell_command
    config:
      # Using single quotes to avoid escaping
      command: 'echo ''{"message": "Hello \"World\"", "path": "/home/user"}'''
      parse_mode: "json"

  # Using awk for text processing
  - name: process_csv
    plugin: shell_command
    config:
      command: "echo -e 'name,score\nAlice,95\nBob,87\nCarol,92' | awk -F',' 'NR>1 {sum+=$2; count++} END {print sum/count}'"

  # Chaining commands with intermediate files
  - name: download_and_process
    plugin: shell_command
    config:
      command: "curl -s https://api.github.com/users/github | tee github-user.json | jq '.public_repos'"
      working_dir: "/tmp"

  # Using sed for text transformation
  - name: transform_text
    plugin: shell_command
    config:
      command: 'echo "Hello, World! This is a TEST." | sed -e "s/World/Universe/g" -e "s/TEST/demo/g"'

  # Base64 encoding/decoding
  - name: encode_secret
    plugin: shell_command
    config:
      command: 'echo -n "my-secret-value" | base64'

  # Finding and counting files
  - name: count_python_files
    plugin: shell_command
    config:
      command: "find . -name '*.py' -type f | wc -l"
      working_dir: "./src"

  # Using grep with regex
  - name: find_todos
    plugin: shell_command
    config:
      command: 'grep -n "TODO\|FIXME" *.py | head -10'
      working_dir: "./src/plugins"
      success_exit_codes: [0, 1]  # grep returns 1 if no matches

  # Environment variable expansion
  - name: show_env
    plugin: shell_command
    config:
      command: 'echo "User: $USER, Home: $HOME, Custom: $MY_VAR"'
      env:
        MY_VAR: "custom-value"

  # JSON manipulation with jq filters
  - name: complex_jq
    plugin: shell_command
    config:
      command: |
        echo '[
          {"name": "prod-1", "status": "running", "cpu": 45},
          {"name": "prod-2", "status": "stopped", "cpu": 0},
          {"name": "dev-1", "status": "running", "cpu": 80}
        ]' | jq '[.[] | select(.status == "running") | {name, cpu}] | sort_by(.cpu) | reverse'
      parse_mode: "json"
```

## ⚙️ Configuration Reference

### Required Parameters

| Parameter | Type | Description | Example |
|-----------|------|-------------|---------|
| `command` | string | The shell command to execute | `"npm test"` |

### Optional Parameters

| Parameter | Type | Default | Description | Example |
|-----------|------|---------|-------------|---------|
| `timeout` | int | 600 | Max execution time in seconds (1-3600) | `300` |
| `working_dir` | string | Current dir | Directory to execute command in | `"./app"` |
| `env` | dict | {} | Additional environment variables | `{"NODE_ENV": "test"}` |
| `parse_mode` | string | "text" | How to parse output: "text" or "json" | `"json"` |
| `success_exit_codes` | list | [0] | Which exit codes indicate success | `[0, 1]` |
| `capture_stderr` | bool | true | Capture stderr separately | `false` |
| `shell_mode` | bool | true | Execute through shell (enables pipes, redirects) | `false` |
| `shell` | string | auto | Shell to use (bash, sh, powershell, cmd) | `"bash"` |
| `shell_args` | list | [] | Additional shell arguments | `["-x"]` |
| `stream_output` | bool | false | Stream output in chunks | `true` |
| `buffer_size` | int | 8192 | Buffer size for streaming (bytes) | `16384` |

### Output Fields

| Field | Type | Always Present | Description |
|-------|------|----------------|-------------|
| `stdout` | string | ✅ | Standard output from command |
| `stderr` | string | ✅ | Standard error output |
| `exit_code` | int | ✅ | Command exit code |
| `command_executed` | string | ✅ | Actual command that ran |
| `execution_time` | float | ✅ | Execution time in seconds |
| `parsed_data` | dict/null | ❌ | Parsed JSON (if parse_mode="json") |
| `shell_used` | string/null | ❌ | Shell used (if shell_mode=true) |
| `was_streamed` | bool | ✅ | Whether output was streamed |

**Aliases for backward compatibility:**
- `text` → `stdout`
- `data` → `parsed_data`

## 🔒 Security Features

### Automatic Command Blocking

The following dangerous commands are automatically blocked:

```bash
# ❌ These will be rejected:
rm -rf /
rm -rf /*
format c:
dd if=/dev/zero of=/dev/sda
mkfs.ext4 /dev/sda
:(){ :|:& };:  # Fork bomb
chmod -R 777 /
```

### Shell-Specific Security

Additional patterns are blocked based on the shell:

```python
# PowerShell dangerous patterns:
"Invoke-Expression"  # Arbitrary code execution
"iex "              # Invoke-Expression alias
"-EncodedCommand"   # Obfuscated commands

# CMD dangerous patterns:
"del /s /q C:\\"    # Recursive deletion
"format "           # Disk formatting
```

### Path Traversal Protection

```bash
# ❌ This will be rejected:
working_dir: "../../etc"  # Contains '..'

# ✅ This is OK:
working_dir: "/home/user/project"
```

### Environment Variable Filtering

These sensitive variables are automatically filtered:
- `AWS_SECRET_ACCESS_KEY`, `AWS_SESSION_TOKEN`
- `GITHUB_TOKEN`, `GITLAB_TOKEN`
- `DATABASE_PASSWORD`, `API_KEY`
- And many more...

## 💡 Tips & Best Practices

### 1. Always Set Appropriate Timeouts
```yaml
# Bad: Using default 600s for quick commands
- name: echo_test
  plugin: shell_command
  config:
    command: "echo 'test'"  # Wastes 10 minutes if hung

# Good: Set reasonable timeout
- name: echo_test
  plugin: shell_command
  config:
    command: "echo 'test'"
    timeout: 5  # 5 seconds is plenty
```

### 2. Handle Exit Codes Properly
```yaml
# For commands that use exit codes meaningfully
- name: check_file
  plugin: shell_command
  config:
    command: "test -f important.txt"
    success_exit_codes: [0]  # 0 = file exists, 1 = doesn't exist

# For commands that return warnings as exit code 1
- name: lint_code
  plugin: shell_command
  config:
    command: "eslint src/"
    success_exit_codes: [0, 1]  # 0 = no issues, 1 = warnings only
```

### 3. Use JSON Output for Structured Data
```yaml
# Instead of parsing text output...
- name: get_users_text
  plugin: shell_command
  config:
    command: "cat /etc/passwd | cut -d: -f1"

# Use JSON when possible
- name: get_users_json
  plugin: shell_command
  config:
    command: "python -c \"import pwd, json; print(json.dumps([u.pw_name for u in pwd.getpwall()]))\""
    parse_mode: "json"
```

### 4. Secure Sensitive Data
```yaml
# Bad: Hardcoding secrets
- name: deploy
  plugin: shell_command
  config:
    command: "deploy.sh --key abc123"  # Don't do this!

# Good: Use environment variables
- name: deploy
  plugin: shell_command
  config:
    command: "deploy.sh"
    env:
      DEPLOY_KEY: "{{secrets.deploy_key}}"  # From secure storage
```

### 5. Use Working Directory for Context
```yaml
# Option 1: Use working_dir
- name: build
  plugin: shell_command
  config:
    command: "npm run build"
    working_dir: "/app"

# Option 2: Use shell commands (since shell mode is default)
- name: build_with_cd
  plugin: shell_command
  config:
    command: "cd /app && npm run build"
```

### 6. Choose the Right Shell
```yaml
# For cross-platform scripts, be explicit
- name: unix_only
  plugin: shell_command
  config:
    command: "source ~/.bashrc && mycommand"
    shell: "bash"  # Won't work on Windows

# For Windows-specific tasks
- name: windows_only
  plugin: shell_command
  config:
    command: "Get-WmiObject Win32_LogicalDisk"
    shell: "powershell"
```

## ⚠️ Limitations

1. **No Interactive Commands** - Commands requiring user input aren't supported yet
   - This requires the suspend/resume infrastructure (coming in future update)

2. **Output Size Limits** - Very large outputs may be truncated to prevent memory issues
   - Default limit: 10MB

3. **Platform Differences** - Some commands work differently on Windows vs Unix
   - Use appropriate shell settings for your platform

4. **Streaming Callbacks** - Real-time streaming callbacks are not yet implemented
   - Currently, streaming mode reads output in chunks but still returns buffered data

## 🔜 Coming Soon

- **Interactive command support** with suspend/resume capabilities
- **Real-time streaming callbacks** for progress monitoring
- **Command templates** for common operations
- **PTY support** for full terminal emulation

## 🤝 Contributing

Found a bug or have a feature request? Please [open an issue](https://github.com/your-repo/issues).

### Running Tests

```bash
# Run all shell command plugin tests
pdm run pytest tests/plugins/core/shell_command/ -v

# Run specific test
pdm run pytest tests/plugins/core/shell_command/test_plugin.py::test_simple_echo_command -v
```