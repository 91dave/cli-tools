---
name: >-
  azdo-cli
description: >-
  Command-line interface for Azure DevOps — manage work items, run WIQL queries, and manage comments via the Azure DevOps REST API.
---

# azdo-cli

CLI harness for **Azure DevOps** — work items, queries, and comments from the command line.

## Installation

```bash
pip install -e .   # from azdo/
```

**Prerequisites:**
- Python 3.10+
- Azure CLI installed and logged in: `az login --tenant your-tenant.onmicrosoft.com`

## Usage

```bash
# Setup
azdo-cli auth set-defaults --org AMDigitalTech --project Technology --tenant your-tenant.onmicrosoft.com

# Check auth
azdo-cli auth status

# JSON output for agents
azdo-cli --json workitem show 12345
azdo-cli --json query mine

# Interactive REPL
azdo-cli
```

## Command Groups

### Auth
| Command | Description |
|---------|-------------|
| `set-defaults` | Set default org/project/tenant |
| `status` | Check authentication status |

### Workitem
| Command | Description |
|---------|-------------|
| `show <id>` | Show a work item by ID |
| `list` | List work items with filters (`--state`, `--type`, `--assigned-to`, `--area`, `--iteration`, `--top`) |
| `search <text>` | Search work items by title |
| `children <id>` | List child work items of a parent |
| `update <id>` | Update fields (`--state`, `--title`, `--assigned-to`, `--field key=value`) |
| `create` | Create a work item (`--type`, `--title`, `--state`, `--parent`, `--field key=value`) |

### Comment
| Command | Description |
|---------|-------------|
| `list <id>` | List comments on a work item |
| `add <id> <text>` | Add a comment to a work item |

### Attachment
| Command | Description |
|---------|-------------|
| `list <id>` | List attached files and images embedded in fields and comments |
| `download <id>` | Download them (`--output-dir`, `--name`, `--overwrite`); default directory `./attachments-<id>` |

### Query
| Command | Description |
|---------|-------------|
| `mine` | Get active work items assigned to current user |
| `run <wiql>` | Execute a raw WIQL query |

## Common Examples

```bash
# Get a specific work item as JSON
azdo-cli --json workitem show 12345

# List active bugs assigned to me
azdo-cli --json workitem list --state Active --type Bug --assigned-to @Me

# Search for items by title
azdo-cli --json workitem search "login"

# Get my active work items
azdo-cli --json query mine

# Run a custom WIQL query
azdo-cli --json query run "SELECT [System.Id], [System.Title] FROM WorkItems WHERE [System.State] = 'Active' AND [System.WorkItemType] = 'Bug'"

# List comments on a work item
azdo-cli --json comment list 12345

# Add a comment
azdo-cli comment add 12345 "Work completed"

# Download all attachments (JSON output gives each file's path)
azdo-cli --json attachment download 12345 -o /tmp/12345

# Create a child task with a Markdown description
azdo-cli --json workitem create --type Task --title "Implement feature" --parent 12345 \
  --field "System.Description=# Summary\n\n- Step one\n- Step two"

# Update work item state
azdo-cli workitem update 12345 --state Done
```

## For AI Agents

1. **Always use `--json` flag** for parseable output
2. **Use Markdown for rich text fields** — Description, Acceptance Criteria, Repro Steps, and all custom rich text fields are automatically formatted as Markdown. Write content in Markdown syntax (headings, lists, bold, code blocks, tables, etc.). Do **not** use HTML.
3. **Set defaults first** to avoid passing IDs on every call:
   `auth set-defaults --org AMDigitalTech --project Technology --tenant your-tenant.onmicrosoft.com`
4. **Check return codes** — 0 for success, non-zero for errors
5. **Use env vars** for CI: `AZDO_ORG`, `AZDO_PROJECT`, `AZDO_TENANT`, `AZDO_PAT`
6. **`query mine`** is the fastest way to get current user's active items
7. **`workitem show <id>`** returns full details including parent/child relations

## Version

1.0.0
