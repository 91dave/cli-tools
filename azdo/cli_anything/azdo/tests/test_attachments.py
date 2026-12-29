"""Tests for attachments: discovery, file naming, and downloading."""

import json
from unittest.mock import MagicMock, patch

import pytest
from click.testing import CliRunner

from cli_anything.azdo.azdo_cli import cli
from cli_anything.azdo.core.attachments import download_attachments, list_attachments
from cli_anything.azdo.utils.azdo_backend import api_download

MODULE = "cli_anything.azdo.core.attachments"
BACKEND = "cli_anything.azdo.utils.azdo_backend"
LOG_ID = "b379c08a-c373-49ed-8ea2-f5426dac40f4"
IMAGE_ID = "3e07a858-36eb-4456-b882-b84470289202"
OTHER_IMAGE_ID = "02f95383-9f44-406f-99df-bcfb778645fe"


def attachment_url(attachment_id):
    return f"https://dev.azure.com/Org/project/_apis/wit/attachments/{attachment_id}"


def relation(attachment_id, name):
    return {
        "rel": "AttachedFile",
        "url": attachment_url(attachment_id),
        "attributes": {
            "name": name,
            "resourceSize": 12,
            "resourceCreatedDate": "2026-12-29T10:24:19.807Z",
        },
    }


@pytest.fixture
def work_item():
    raw = {"id": 42, "fields": {}, "relations": []}
    comments = {"count": 0, "comments": []}
    with patch(f"{MODULE}.api_get", return_value=raw), patch(
        f"{MODULE}.list_comments", return_value=comments
    ):
        yield raw, comments


@pytest.fixture
def downloads():
    def write_id(attachment_id, destination, auth_header):
        destination.write_text(attachment_id)

    with patch(f"{MODULE}.get_auth_header", return_value={"Authorization": "x"}), patch(
        f"{MODULE}._download", side_effect=write_id
    ) as mock:
        yield mock


class TestListAttachments:

    def test_lists_attached_files_and_ignores_other_relations(self, work_item):
        work_item[0]["relations"] = [
            {"rel": "System.LinkTypes.Hierarchy-Reverse", "url": "https://x/workitems/1"},
            relation(LOG_ID, "error.log"),
        ]
        assert list_attachments(42) == [{
            "id": LOG_ID,
            "name": "error.log",
            "size": 12,
            "created_date": "2026-12-29T10:24:19.807Z",
            "source": "attachment",
        }]

    def test_no_relations_key(self, work_item):
        del work_item[0]["relations"]
        assert list_attachments(42) == []

    def test_finds_inline_image_in_html_field(self, work_item):
        work_item[0]["fields"] = {
            "System.Id": 42,
            "System.Description":
                f'<img src="{attachment_url(IMAGE_ID)}?download=true&amp;fileName=my%20shot.png">',
        }
        [found] = list_attachments(42)
        assert (found["id"], found["name"], found["source"]) == (
            IMAGE_ID, "my shot.png", "System.Description")

    def test_finds_markdown_image_with_brackets_in_name(self, work_item):
        work_item[0]["fields"] = {
            "System.Description": f"![x]({attachment_url(IMAGE_ID)}?fileName=shot(1).png) text",
        }
        assert list_attachments(42)[0]["name"] == "shot(1).png"

    def test_finds_inline_image_in_comment(self, work_item):
        work_item[1]["comments"] = [
            {"id": 7, "text": f'<img src="{attachment_url(IMAGE_ID)}?fileName=image.png">'},
        ]
        assert list_attachments(42)[0]["source"] == "comment 7"

    def test_attached_file_also_linked_inline_is_listed_once(self, work_item):
        work_item[0]["relations"] = [relation(LOG_ID, "error.log")]
        work_item[0]["fields"] = {
            "Custom.Steps": f'<a href="{attachment_url(LOG_ID.upper())}?fileName=error.log">',
        }
        [found] = list_attachments(42)
        assert found["source"] == "attachment"


class TestDownloadAttachments:

    def test_downloads_into_created_directory(self, work_item, downloads, tmp_path):
        work_item[0]["relations"] = [relation(LOG_ID, "error.log")]
        target = tmp_path / "new" / "dir"
        [result] = download_attachments(42, target)
        assert result["path"] == str(target / "error.log")
        assert (target / "error.log").read_text() == LOG_ID

    def test_same_named_files_are_all_kept(self, work_item, downloads, tmp_path):
        work_item[0]["relations"] = [
            relation(IMAGE_ID, "image.png"), relation(OTHER_IMAGE_ID, "Image.png"),
        ]
        download_attachments(42, tmp_path)
        assert {p.name: p.read_text() for p in tmp_path.iterdir()} == {
            f"image-{IMAGE_ID}.png": IMAGE_ID,
            f"Image-{OTHER_IMAGE_ID}.png": OTHER_IMAGE_ID,
        }

    @pytest.mark.parametrize("name,expected", [
        ("../../evil.sh", "evil.sh"),
        ("..\\..\\evil.sh", "evil.sh"),
        ("/etc/passwd", "passwd"),
        ("a:b?.log", "a_b_.log"),
        ("..", LOG_ID),
        ("", LOG_ID),
    ])
    def test_unsafe_names_stay_in_directory(self, work_item, downloads, tmp_path, name, expected):
        work_item[0]["relations"] = [relation(LOG_ID, name)]
        [result] = download_attachments(42, tmp_path)
        assert result["path"] == str(tmp_path / expected)

    def test_existing_file_blocks_all_downloads(self, work_item, downloads, tmp_path):
        work_item[0]["relations"] = [
            relation(IMAGE_ID, "image.png"), relation(LOG_ID, "error.log"),
        ]
        (tmp_path / "error.log").write_text("mine")
        with pytest.raises(FileExistsError, match="error.log.*--overwrite"):
            download_attachments(42, tmp_path)
        assert (tmp_path / "error.log").read_text() == "mine"
        downloads.assert_not_called()

    def test_overwrite_replaces_existing_file(self, work_item, downloads, tmp_path):
        work_item[0]["relations"] = [relation(LOG_ID, "error.log")]
        (tmp_path / "error.log").write_text("old")
        download_attachments(42, tmp_path, overwrite=True)
        assert (tmp_path / "error.log").read_text() == LOG_ID

    def test_names_filter(self, work_item, downloads, tmp_path):
        work_item[0]["relations"] = [
            relation(IMAGE_ID, "image.png"), relation(LOG_ID, "error.log"),
        ]
        results = download_attachments(42, tmp_path, names=("ERROR.log",))
        assert [r["id"] for r in results] == [LOG_ID]

    def test_unknown_name_is_an_error(self, work_item, downloads, tmp_path):
        work_item[0]["relations"] = [relation(LOG_ID, "error.log")]
        with pytest.raises(ValueError, match="nope.txt"):
            download_attachments(42, tmp_path, names=("error.log", "nope.txt"))
        downloads.assert_not_called()

    def test_one_failure_does_not_stop_the_rest(self, work_item, downloads, tmp_path):
        work_item[0]["relations"] = [
            relation(IMAGE_ID, "image.png"), relation(LOG_ID, "error.log"),
        ]
        downloads.side_effect = [RuntimeError("404"), None]
        failed, succeeded = download_attachments(42, tmp_path)
        assert failed["error"] == "404" and "path" not in failed
        assert "error" not in succeeded

    def test_no_attachments_creates_nothing(self, work_item, downloads, tmp_path):
        assert download_attachments(42, tmp_path / "out") == []
        assert not (tmp_path / "out").exists()


class TestApiDownload:

    @pytest.fixture
    def response(self, monkeypatch):
        monkeypatch.setenv("AZDO_ORG", "Org")
        resp = MagicMock(status_code=200)
        resp.__enter__.return_value = resp
        with patch(f"{BACKEND}.requests.request", return_value=resp) as request:
            resp.request_mock = request
            yield resp

    def test_streams_binary_content_to_file(self, response, tmp_path):
        response.iter_content.return_value = [b"\xef\xbb\xbf\x00", b"\xff"]
        api_download("/wit/attachments/1", tmp_path / "f.bin", {"Authorization": "x"})
        assert (tmp_path / "f.bin").read_bytes() == b"\xef\xbb\xbf\x00\xff"
        args, kwargs = response.request_mock.call_args
        assert args == ("GET", "https://dev.azure.com/Org/_apis/wit/attachments/1")
        assert kwargs["stream"] is True

    @pytest.mark.parametrize("status", [203, 302, 404])
    def test_non_200_is_an_error_and_writes_nothing(self, response, tmp_path, status):
        response.status_code = status
        response.content = b'{"message": "nope"}'
        with pytest.raises(RuntimeError, match=f"{status}: nope"):
            api_download("/wit/attachments/1", tmp_path / "f.bin", {})
        assert list(tmp_path.iterdir()) == []

    def test_interrupted_download_keeps_existing_file(self, response, tmp_path):
        def interrupted(chunk_size):
            yield b"partial"
            raise ConnectionError("dropped")

        response.iter_content.side_effect = interrupted
        (tmp_path / "f.bin").write_bytes(b"old")
        with pytest.raises(ConnectionError):
            api_download("/wit/attachments/1", tmp_path / "f.bin", {})
        assert [p.name for p in tmp_path.iterdir()] == ["f.bin"]
        assert (tmp_path / "f.bin").read_bytes() == b"old"


class TestAttachmentCommands:

    @patch(f"{MODULE}.list_attachments")
    def test_list(self, mock_list):
        mock_list.return_value = [{"id": LOG_ID, "name": "error.log"}]
        result = CliRunner().invoke(cli, ["--json", "attachment", "list", "42"])
        assert result.exit_code == 0
        assert json.loads(result.output) == mock_list.return_value

    @patch(f"{MODULE}.download_attachments")
    def test_download_defaults_to_work_item_directory(self, mock_download):
        mock_download.return_value = [{"name": "error.log", "path": "p/error.log"}]
        result = CliRunner().invoke(cli, ["attachment", "download", "42"])
        assert result.exit_code == 0
        assert "p/error.log" in result.output
        mock_download.assert_called_once_with(42, "attachments-42", names=(), overwrite=False)

    @patch(f"{MODULE}.download_attachments")
    def test_download_options(self, mock_download):
        mock_download.return_value = []
        result = CliRunner().invoke(cli, [
            "attachment", "download", "42", "-o", "out", "--name", "a", "--name", "b", "--overwrite",
        ])
        assert result.exit_code == 0
        mock_download.assert_called_once_with(42, "out", names=("a", "b"), overwrite=True)

    @patch(f"{MODULE}.download_attachments")
    def test_download_exits_non_zero_when_a_file_fails(self, mock_download):
        mock_download.return_value = [{"name": "error.log", "error": "404"}]
        result = CliRunner().invoke(cli, ["--json", "attachment", "download", "42"])
        assert result.exit_code == 1
        assert json.loads(result.output) == mock_download.return_value
