"""Model connection management — links between model objects.

Connections represent relationships (API calls, data flows, dependencies)
between model objects in a landscape version.
"""

from typing import Any

from cli_anything.icepanel.utils.icepanel_backend import (
    api_get,
    api_post,
    api_put,
    api_patch,
    api_delete,
    _get_default_landscape_id,
    _get_default_version_id,
)


def _lv(landscape_id: str | None, version_id: str | None) -> tuple[str, str]:
    lid = landscape_id or _get_default_landscape_id()
    if not lid:
        raise RuntimeError("Landscape ID required.")
    vid = version_id or _get_default_version_id()
    return lid, vid


def _base(lid: str, vid: str) -> str:
    return f"/landscapes/{lid}/versions/{vid}/model/connections"


def _get_ancestor_ids(object_id: str, obj_map: dict) -> set[str]:
    """Walk up the parent chain and return all ancestor IDs (including self)."""
    ids = {object_id}
    current = object_id
    while current in obj_map:
        parent = obj_map[current].get("parentId")
        if not parent or parent in ids:
            break
        ids.add(parent)
        current = parent
    return ids


def _get_descendant_ids(object_id: str, obj_map: dict) -> set[str]:
    """Walk down the child tree and return all descendant IDs (including self)."""
    ids = {object_id}
    queue = [object_id]
    while queue:
        current = queue.pop()
        for oid, obj in obj_map.items():
            if obj.get("parentId") == current and oid not in ids:
                ids.add(oid)
                queue.append(oid)
    return ids


def list_connections(
    landscape_id: str | None = None,
    version_id: str | None = None,
    name_filter: str | None = None,
    origin_filter: str | None = None,
    target_filter: str | None = None,
    include_ancestors: bool = False,
    include_descendants: bool = True,
) -> dict:
    """List model connections with optional client-side filtering.

    Args:
        name_filter: Substring match on connection name (case-insensitive).
        origin_filter: Filter by origin model object ID.
        target_filter: Filter by target model object ID.
        include_ancestors: When filtering by origin/target, also match connections
            from/to ancestor objects (parent systems). This finds system-level
            connections that logically apply to child apps/stores.
        include_descendants: When filtering by origin/target, also match connections
            from/to descendant objects (child apps/stores/components). Default: True.
    """
    lid, vid = _lv(landscape_id, version_id)
    data = api_get(_base(lid, vid))
    conns = data.get("modelConnections", [])

    if name_filter:
        search = name_filter.lower()
        conns = [c for c in conns if search in c.get("name", "").lower()]

    # Build object map for hierarchy traversal if needed
    obj_map = None
    if (origin_filter or target_filter) and (include_ancestors or include_descendants):
        from cli_anything.icepanel.core.model_objects import _lv as _obj_lv
        obj_data = api_get(f"/landscapes/{lid}/versions/{vid}/model/objects")
        obj_map = {o["id"]: o for o in obj_data.get("modelObjects", [])}

    if origin_filter:
        if obj_map:
            origin_ids = set()
            if include_ancestors:
                origin_ids |= _get_ancestor_ids(origin_filter, obj_map)
            if include_descendants:
                origin_ids |= _get_descendant_ids(origin_filter, obj_map)
            if not origin_ids:  # neither flag matched (shouldn't happen)
                origin_ids = {origin_filter}
            conns = [c for c in conns if c.get("originId") in origin_ids]
        else:
            conns = [c for c in conns if c.get("originId") == origin_filter]

    if target_filter:
        if obj_map:
            target_ids = set()
            if include_ancestors:
                target_ids |= _get_ancestor_ids(target_filter, obj_map)
            if include_descendants:
                target_ids |= _get_descendant_ids(target_filter, obj_map)
            if not target_ids:
                target_ids = {target_filter}
            conns = [c for c in conns if c.get("targetId") in target_ids]
        else:
            conns = [c for c in conns if c.get("targetId") == target_filter]

    # Enrich with object names if we have the map
    if obj_map:
        return {"count": len(conns), "model_connections": [_fmt_enriched(c, obj_map) for c in conns]}
    return {"count": len(conns), "model_connections": [_fmt(c) for c in conns]}


def create_connection(
    origin_id: str,
    target_id: str,
    name: str = "",
    direction: str = "outgoing",
    landscape_id: str | None = None,
    version_id: str | None = None,
    **kwargs,
) -> dict:
    """Create a connection between two model objects.

    Args:
        origin_id: Source model object ID.
        target_id: Target model object ID.
        name: Connection label/name.
        direction: Connection direction (default: 'outgoing'). Required by API.
        **kwargs: description, status, tagIds, technologyIds,
                  viaId, labels, links, handleId.
    """
    lid, vid = _lv(landscape_id, version_id)
    body: dict[str, Any] = {
        "originId": origin_id, "targetId": target_id,
        "name": name, "direction": direction,
    }
    for key in ("description", "status", "tagIds",
                "technologyIds", "viaId", "labels", "links", "handleId"):
        if key in kwargs and kwargs[key] is not None:
            body[key] = kwargs[key]
    data = api_post(_base(lid, vid), body)
    return data.get("modelConnection", data)


def get_connection(
    connection_id: str,
    landscape_id: str | None = None,
    version_id: str | None = None,
) -> dict:
    """Get a connection by ID."""
    lid, vid = _lv(landscape_id, version_id)
    data = api_get(f"{_base(lid, vid)}/{connection_id}")
    return _fmt(data.get("modelConnection", data))


def upsert_connection(
    connection_id: str,
    origin_id: str,
    target_id: str,
    name: str = "",
    landscape_id: str | None = None,
    version_id: str | None = None,
    **kwargs,
) -> dict:
    """Create or replace a connection by ID (idempotent PUT)."""
    lid, vid = _lv(landscape_id, version_id)
    body: dict[str, Any] = {"originId": origin_id, "targetId": target_id, "name": name}
    body.update({k: v for k, v in kwargs.items() if v is not None})
    data = api_put(f"{_base(lid, vid)}/{connection_id}", body)
    return data.get("modelConnection", data)


def update_connection(
    connection_id: str,
    landscape_id: str | None = None,
    version_id: str | None = None,
    **kwargs,
) -> dict:
    """Partially update a connection."""
    lid, vid = _lv(landscape_id, version_id)
    body = {k: v for k, v in kwargs.items() if v is not None}
    if not body:
        raise ValueError("No fields provided for update.")
    data = api_patch(f"{_base(lid, vid)}/{connection_id}", body)
    return data.get("modelConnection", data)


def delete_connection(
    connection_id: str,
    landscape_id: str | None = None,
    version_id: str | None = None,
) -> dict:
    """Delete a connection."""
    lid, vid = _lv(landscape_id, version_id)
    return api_delete(f"{_base(lid, vid)}/{connection_id}")


def generate_description(
    connection_id: str,
    landscape_id: str | None = None,
    version_id: str | None = None,
) -> dict:
    """Generate an AI description for a connection."""
    lid, vid = _lv(landscape_id, version_id)
    return api_post(f"{_base(lid, vid)}/{connection_id}/generate-description")


def export_csv(
    landscape_id: str | None = None,
    version_id: str | None = None,
) -> dict:
    """Export all connections as CSV."""
    lid, vid = _lv(landscape_id, version_id)
    return api_get(f"{_base(lid, vid)}/export/csv")


def _fmt(data: dict) -> dict:
    return {
        "id": data.get("id", ""),
        "name": data.get("name", ""),
        "origin_id": data.get("originId", ""),
        "target_id": data.get("targetId", ""),
        "direction": data.get("direction"),
        "description": data.get("description", ""),
        "status": data.get("status", ""),
        "via_id": data.get("viaId"),
        "tag_ids": data.get("tagIds", []),
        "technology_ids": data.get("technologyIds", []),
        "created_at": data.get("createdAt", ""),
        "updated_at": data.get("updatedAt", ""),
    }


def _fmt_enriched(data: dict, obj_map: dict) -> dict:
    """Format connection with resolved object names for clarity."""
    origin_id = data.get("originId", "")
    target_id = data.get("targetId", "")
    origin_obj = obj_map.get(origin_id, {})
    target_obj = obj_map.get(target_id, {})
    return {
        "id": data.get("id", ""),
        "name": data.get("name", ""),
        "origin_id": origin_id,
        "origin_name": origin_obj.get("name", ""),
        "origin_type": origin_obj.get("type", ""),
        "target_id": target_id,
        "target_name": target_obj.get("name", ""),
        "target_type": target_obj.get("type", ""),
        "direction": data.get("direction"),
        "description": data.get("description", ""),
        "status": data.get("status", ""),
        "via_id": data.get("viaId"),
        "tag_ids": data.get("tagIds", []),
        "technology_ids": data.get("technologyIds", []),
        "created_at": data.get("createdAt", ""),
        "updated_at": data.get("updatedAt", ""),
    }
