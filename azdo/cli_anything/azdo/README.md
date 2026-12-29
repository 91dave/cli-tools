# azdo-cli

Azure DevOps work item CLI — part of the cli-anything toolkit.

## Prerequisites

1. **Azure CLI** installed: https://learn.microsoft.com/en-us/cli/azure/install-azure-cli
2. **Logged in**: `az login --tenant your-tenant.onmicrosoft.com`

## Installation

```bash
cd azdo
pip install -e ".[dev]"
```

## Quick Start

```bash
# Configure defaults
azdo-cli auth set-defaults \
  --org AMDigitalTech \
  --project Technology \
  --tenant your-tenant.onmicrosoft.com

# Check auth status
azdo-cli auth status

# JSON output for agents
azdo-cli --json auth status
```

## Authentication

Token is acquired automatically via:
```bash
az account get-access-token --resource 499b84ac-1321-427f-aa17-267ca6975798 --tenant your-tenant.onmicrosoft.com
```

**PAT fallback**: Set `AZDO_PAT` environment variable to use a Personal Access Token instead.

## Environment Variables

| Variable | Description | Default |
|----------|-------------|---------|
| `AZDO_ORG` | Organization name | From config |
| `AZDO_PROJECT` | Project name | From config |
| `AZDO_TENANT` | Azure AD tenant | From config |
| `AZDO_PAT` | Personal Access Token (fallback) | None |

## Command Groups

| Group | Commands | Description |
|-------|----------|-------------|
| `auth` | `status`, `set-defaults` | Authentication and configuration |
| `workitem` | `show`, `list`, `search`, `children`, `update`, `create` | Work item operations |
| `comment` | `list`, `add` | Work item comments |
| `attachment` | `list`, `download` | Attached files and inline images |
| `query` | `run`, `mine` | WIQL query operations |

## Markdown in Rich Text Fields

Rich text fields (Description, Acceptance Criteria, Repro Steps, and custom HTML fields) are **automatically set to Markdown format** when created or updated via this CLI.

Use standard Markdown syntax:

```bash
azdo-cli workitem create --type Task --title "My task" \
  --field "System.Description=# Overview

- Item one
- Item two

**Bold** and *italic* supported."
```

The CLI discovers which fields are rich text by querying the Azure DevOps field definitions API. Results are cached per-project at `~/.cli-anything-azdo/{project}-html-fields.json` for 7 days.

> **Note:** Once a field is set to Markdown via the API, it cannot be reverted to HTML. This matches the Azure DevOps UI behaviour.

## Running Tests

```bash
# Unit tests (mocked, no network)
pytest

# Integration tests (requires az login)
pytest -m integration
```
