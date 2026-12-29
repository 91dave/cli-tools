"""Work item attachments: list and download attached files and inline images."""

import re
from collections import Counter
from html import unescape
from pathlib import Path
from typing import Iterator, Sequence
from urllib.parse import parse_qs

from cli_anything.azdo.core.comments import list_comments
from cli_anything.azdo.utils.azdo_backend import api_download, api_get, get_auth_header

_ATTACHMENT_LINK = re.compile(
    r"/_apis/wit/attachments/(?P<id>[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12})"
    r"(?:\?(?P<query>(?:[^\s\"'<>()]|\([^\s\"'<>()]*\))*))?",
    re.IGNORECASE,
)


def _attached_files(raw: dict) -> Iterator[dict]:
    for relation in raw.get("relations") or []:
        if relation.get("rel") != "AttachedFile":
            continue
        attributes = relation.get("attributes", {})
        yield {
            "id": relation["url"].rsplit("/", 1)[-1].lower(),
            "name": attributes.get("name", ""),
            "size": attributes.get("resourceSize"),
            "created_date": attributes.get("resourceCreatedDate"),
            "source": "attachment",
        }


def _inline_files(text: str, source: str) -> Iterator[dict]:
    for link in _ATTACHMENT_LINK.finditer(unescape(text)):
        query = {k.lower(): v for k, v in parse_qs(link["query"] or "").items()}
        yield {
            "id": link["id"].lower(),
            "name": query.get("filename", [""])[0],
            "size": None,
            "created_date": None,
            "source": source,
        }


def list_attachments(work_item_id: int) -> list[dict]:
    """List files attached to a work item or embedded in its fields and comments."""
    raw = api_get(f"/wit/workitems/{work_item_id}", params={"$expand": "all"})
    found = list(_attached_files(raw))
    for field, value in raw.get("fields", {}).items():
        if isinstance(value, str):
            found.extend(_inline_files(value, field))
    for comment in list_comments(work_item_id)["comments"]:
        found.extend(_inline_files(comment["text"], f"comment {comment['id']}"))

    unique = {}
    for attachment in found:
        unique.setdefault(attachment["id"], attachment)
    return list(unique.values())


def _safe_filename(attachment: dict) -> str:
    basename = re.split(r"[/\\]", attachment["name"])[-1]
    return re.sub(r'[<>:"|?*\x00-\x1f]', "_", basename).rstrip(". ") or attachment["id"]


def _assign_filenames(attachments: list[dict]) -> dict[str, str]:
    """Map attachment IDs to filenames, adding the ID to names that would clash."""
    names = {a["id"]: _safe_filename(a) for a in attachments}
    # Windows filesystems are case-insensitive
    uses = Counter(name.lower() for name in names.values())
    for attachment_id, name in names.items():
        if uses[name.lower()] > 1:
            path = Path(name)
            names[attachment_id] = f"{path.stem}-{attachment_id}{path.suffix}"
    return names


def _select_by_name(attachments: list[dict], names: Sequence[str]) -> list[dict]:
    wanted = {name.lower() for name in names}
    available = {a["name"].lower() for a in attachments}
    missing = [name for name in names if name.lower() not in available]
    if missing:
        raise ValueError(f"No attachment named: {', '.join(missing)}")
    return [a for a in attachments if a["name"].lower() in wanted]


def _download(attachment_id: str, destination: Path, auth_header: dict) -> None:
    api_download(f"/wit/attachments/{attachment_id}", destination, auth_header)


def download_attachments(
    work_item_id: int,
    output_dir: str | Path,
    names: Sequence[str] = (),
    overwrite: bool = False,
) -> list[dict]:
    """Download attachments, returning each with a 'path', or an 'error' if it failed."""
    attachments = list_attachments(work_item_id)
    filenames = _assign_filenames(attachments)
    if names:
        attachments = _select_by_name(attachments, names)
    if not attachments:
        return []

    directory = Path(output_dir)
    destinations = {a["id"]: directory / filenames[a["id"]] for a in attachments}
    existing = [str(path) for path in destinations.values() if path.exists()]
    if existing and not overwrite:
        raise FileExistsError(
            f"Already exists: {', '.join(existing)}. Use --overwrite to replace."
        )

    directory.mkdir(parents=True, exist_ok=True)
    auth_header = get_auth_header()
    results = []
    for attachment in attachments:
        destination = destinations[attachment["id"]]
        try:
            _download(attachment["id"], destination, auth_header)
            results.append({**attachment, "path": str(destination)})
        except Exception as e:
            results.append({**attachment, "error": str(e)})
    return results
