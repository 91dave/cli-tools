# cli-tools

CLI tools for internal platforms and third-party services, built with the
[CLI-Anything](https://github.com/HKUDS/CLI-Anything) methodology.

## Available Tools

| Tool | Install | Description |
|------|---------|-------------|
| `icepanel-cli` | `pip install "icepanel-cli @ git+https://github.com/91dave/cli-tools.git#subdirectory=icepanel"` | IcePanel architecture visualization |
| `azdo-cli` | `pip install "azdo-cli @ git+https://github.com/91dave/cli-tools.git#subdirectory=azdo"` | Azure DevOps work items, queries, and comments |
| `ralph` | `ln -sf /path/to/cli-tools/ralph/ralph.sh ~/.local/bin/ralph` | Autonomous coding agent loop runner |

## Quick Start

Install any Python CLI directly from this repo:

```bash
pip install "icepanel-cli @ git+https://github.com/91dave/cli-tools.git#subdirectory=icepanel"
```

Or for development:

```bash
git clone https://github.com/91dave/cli-tools.git
cd cli-tools/icepanel
pip install -e ".[dev]"
```

### Ralph

Autonomous loop runner that iterates an AI coding agent (pi or Claude Code) over a set of tasks until all work is complete. Supports configurable agent pipelines (`implement`, `plan`, `review`, `test`), task-tracking modes (`taskfile` or Azure DevOps), and customisable prompts.

```bash
# Install (symlink to PATH)
ln -sf "$(pwd)/ralph/ralph.sh" ~/.local/bin/ralph

# Run against a task-file project
ralph /path/to/project

# Run against an Azure DevOps work item (auto-detected)
ralph AB#12345

# Custom agent pipeline
ralph -s plan,implement,review,test /path/to/project
```

See [ralph/README.md](ralph/README.md) for full documentation.

### IcePanel

**Prerequisites:** Python 3.10+, an IcePanel account with an API key ([generate one here](https://app.icepanel.io/settings/api-keys))

```bash
# Install
pip install "icepanel-cli @ git+https://github.com/91dave/cli-tools.git#subdirectory=icepanel"

# Set up authentication
icepanel-cli auth login

# List your organizations
icepanel-cli org list

# Explore model objects
icepanel-cli object list
```

**Upgrading:**

```bash
pip install --upgrade --force-reinstall "icepanel-cli @ git+https://github.com/91dave/cli-tools.git#subdirectory=icepanel"
```

### Azure DevOps

**Prerequisites:** Python 3.10+, [Azure CLI](https://learn.microsoft.com/en-us/cli/azure/install-azure-cli) installed and logged in (`az login --tenant <TENANT>`)

```bash
# Install
pip install "azdo-cli @ git+https://github.com/91dave/cli-tools.git#subdirectory=azdo"

# Configure defaults
azdo-cli auth set-defaults --org <ORG> --project <PROJECT> --tenant <TENANT>

# Check authentication
azdo-cli auth status

# Show a work item
azdo-cli workitem show 12345

# List child work items
azdo-cli workitem children 12345

# Inspect all fields (including custom fields)
azdo-cli workitem fields 12345

# Search by title
azdo-cli workitem search "search text"

# List and add comments
azdo-cli comment list 12345
azdo-cli comment add 12345 "A comment"

# Download attachments and inline images
azdo-cli attachment download 12345

# Interactive REPL
azdo-cli
```

**Upgrading:**

```bash
pip install --upgrade --force-reinstall "azdo-cli @ git+https://github.com/91dave/cli-tools.git#subdirectory=azdo"
```

## Adding a New Tool

See [CONTRIBUTING.md](CONTRIBUTING.md).
