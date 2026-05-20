"""User identity search and resolution.

Provides functions for searching Azure DevOps users by name and
resolving display names to email addresses for assignment.
Uses the Identity Picker API (same as the AzDO web UI typeahead).
"""

from cli_anything.azdo.utils.azdo_backend import api_post


def search_users(query: str) -> list[dict]:
    """Search for users by name or email using the Identity Picker API.

    Args:
        query: Search string (display name, email prefix, etc.).

    Returns:
        List of dicts with keys: id, display_name, email.
    """
    body = {
        "query": query,
        "identityTypes": ["user"],
        "operationScopes": ["ims", "source"],
        "properties": ["DisplayName", "Mail", "ScopeName"],
    }
    response = api_post(
        "/IdentityPicker/Identities",
        data=body,
        use_project=False,
        api_version="7.1-preview.1",
    )

    results = []
    for result_block in response.get("results", []):
        for identity in result_block.get("identities", []):
            # Filter to actual users (skip groups, service accounts etc.)
            if identity.get("entityType") != "User":
                continue
            email = (
                identity.get("signInAddress")
                or identity.get("mail")
            )
            results.append({
                "id": identity.get("entityId"),
                "display_name": identity.get("displayName"),
                "email": email,
            })

    return results


def resolve_user(value: str) -> str:
    """Resolve a user input to an email address suitable for AssignedTo.

    If the value already looks like an email (contains @) or is a special
    token like @Me, it is returned as-is. Otherwise, searches the Identity
    Picker API and:
      - Returns the email if exactly one match
      - Returns the email if one result exactly matches the display name
      - Raises RuntimeError with suggestions if ambiguous or no match

    Args:
        value: User input — could be a name, email, or @Me.

    Returns:
        Email address string.

    Raises:
        RuntimeError: If no match or ambiguous matches.
    """
    # Pass through special tokens and emails
    if value.startswith("@") or "@" in value:
        return value

    matches = search_users(value)

    if not matches:
        raise RuntimeError(f"No users found matching '{value}'.")

    if len(matches) == 1:
        return matches[0]["email"]

    # Check for an exact display name match (case-insensitive)
    value_lower = value.lower()
    exact = [m for m in matches if m["display_name"].lower() == value_lower]
    if len(exact) == 1:
        return exact[0]["email"]

    # Ambiguous — raise with suggestions
    suggestions = "\n".join(
        f"  - {m['display_name']} <{m['email']}>" for m in matches
    )
    raise RuntimeError(
        f"Multiple users found matching '{value}'. Be more specific:\n{suggestions}"
    )
