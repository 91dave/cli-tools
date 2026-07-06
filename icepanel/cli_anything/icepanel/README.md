# icepanel-cli

CLI harness for **IcePanel** — manage architecture landscapes, model objects,
connections, diagrams, flows, versions, tags, domains, and teams from the
command line via the IcePanel REST API.

## Prerequisites

- Python 3.10+
- IcePanel account with API key
  - Generate at: https://app.icepanel.io → Organization Settings → API Keys

## Installation

```bash
cd icepanel/agent-harness
pip install -e .
```

Verify:
```bash
which icepanel-cli
icepanel-cli --help
```

## Quick Start

```bash
# 1. Configure your API key
icepanel-cli auth setup --api-key "YOUR_KEY_ID:YOUR_KEY_SECRET"

# 2. Set defaults to avoid repeating IDs
icepanel-cli auth set-defaults --org-id <ORG_ID> --landscape-id <LANDSCAPE_ID>

# 3. Explore your architecture
icepanel-cli org list
icepanel-cli org landscapes
icepanel-cli object list
icepanel-cli connection list
icepanel-cli flow list
icepanel-cli diagram list

# 4. JSON output for agent consumption
icepanel-cli --json object list
icepanel-cli --json flow export-mermaid <FLOW_ID>

# 5. Interactive REPL
icepanel-cli
```

## Environment Variables

| Variable | Description |
|----------|-------------|
| `ICEPANEL_API_KEY` | API key (overrides config file) |
| `ICEPANEL_ORG_ID` | Default organization ID |
| `ICEPANEL_LANDSCAPE_ID` | Default landscape ID |
| `ICEPANEL_VERSION_ID` | Default version ID |

## Command Groups

| Group | Description |
|-------|-------------|
| `auth` | API key setup, defaults, status |
| `org` | Organization management, list landscapes/users |
| `landscape` | Get/update/delete/duplicate/export/search |
| `version` | Version snapshots and reverts |
| `object` | Model objects (systems, apps, stores, actors) |
| `connection` | Connections between model objects |
| `diagram` | Diagram management and image export |
| `flow` | Flows with Mermaid/text/code export |
| `tag` | Tags and tag groups |
| `domain` | Domains (business capabilities) |
| `team` | Team management |

## Running Tests

```bash
cd icepanel/agent-harness
python3 -m pytest cli_anything/icepanel/tests/ -v

# Force installed mode
CLI_ANYTHING_FORCE_INSTALLED=1 python3 -m pytest cli_anything/icepanel/tests/ -v -s
```
