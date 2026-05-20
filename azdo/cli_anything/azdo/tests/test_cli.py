"""Tests for CLI entry point — command groups, output modes, and invocation."""

import json
import os
import tempfile
from unittest.mock import patch, MagicMock
from click.testing import CliRunner
from cli_anything.azdo.azdo_cli import cli


class TestCliInvocation:
    """Test CLI command invocation via Click's CliRunner."""

    def setup_method(self):
        self.runner = CliRunner()

    def test_help_shows_all_groups(self):
        """Top-level --help lists all command groups."""
        result = self.runner.invoke(cli, ["--help"])
        assert result.exit_code == 0
        for group in ("auth", "workitem", "comment", "query", "user"):
            assert group in result.output

    @patch("cli_anything.azdo.core.auth.get_auth_status")
    def test_json_flag_sets_output_mode(self, mock_auth):
        """--json flag causes JSON output."""
        mock_auth.return_value = {
            "configured": True,
            "authenticated": True,
            "organization": "TestOrg",
            "project": "TestProject",
        }
        result = self.runner.invoke(cli, ["--json", "auth", "status"])
        assert result.exit_code == 0
        data = json.loads(result.output)
        assert data["authenticated"] is True

    @patch("cli_anything.azdo.core.auth.get_auth_status")
    def test_auth_status_command(self, mock_auth):
        """auth status prints human-readable output."""
        mock_auth.return_value = {
            "configured": True,
            "authenticated": True,
            "organization": "AMDigitalTech",
            "project": "Technology",
        }
        result = self.runner.invoke(cli, ["auth", "status"])
        assert result.exit_code == 0
        assert "authenticated" in result.output.lower() or "AMDigitalTech" in result.output

    @patch("cli_anything.azdo.core.auth.set_defaults")
    def test_auth_set_defaults_command(self, mock_set):
        """auth set-defaults saves configuration."""
        mock_set.return_value = {
            "status": "updated",
            "organization": "AMDigitalTech",
            "project": "Technology",
            "tenant": "adammatthewdigital.onmicrosoft.com",
        }
        result = self.runner.invoke(cli, [
            "auth", "set-defaults",
            "--org", "AMDigitalTech",
            "--project", "Technology",
            "--tenant", "adammatthewdigital.onmicrosoft.com",
        ])
        assert result.exit_code == 0
        mock_set.assert_called_once_with("AMDigitalTech", "Technology", "adammatthewdigital.onmicrosoft.com")

    @patch("cli_anything.azdo.core.workitems.get_workitem")
    def test_workitem_show_command(self, mock_get):
        """workitem show fetches and displays a work item."""
        mock_get.return_value = {
            "id": 12345,
            "title": "Test Item",
            "state": "Active",
            "type": "User Story",
        }
        result = self.runner.invoke(cli, ["workitem", "show", "12345"])
        assert result.exit_code == 0
        assert "12345" in result.output
        mock_get.assert_called_once_with(12345, extra_fields=None)

    @patch("cli_anything.azdo.core.workitems.get_workitem")
    def test_workitem_show_with_field_option(self, mock_get):
        """workitem show --field passes extra_fields through."""
        mock_get.return_value = {
            "id": 12345,
            "title": "Test Item",
            "Custom.MyField": "custom value",
        }
        result = self.runner.invoke(cli, [
            "--json", "workitem", "show", "12345",
            "--field", "Custom.MyField",
        ])
        assert result.exit_code == 0
        data = json.loads(result.output)
        assert data["Custom.MyField"] == "custom value"
        mock_get.assert_called_once_with(12345, extra_fields=("Custom.MyField",))

    @patch("cli_anything.azdo.core.workitems.get_workitem_fields")
    def test_workitem_fields_command(self, mock_fields):
        """workitem fields returns all raw fields."""
        mock_fields.return_value = {
            "id": 12345,
            "fields": {
                "Custom.MyField": "val",
                "System.Title": "Test",
            },
        }
        result = self.runner.invoke(cli, ["--json", "workitem", "fields", "12345"])
        assert result.exit_code == 0
        data = json.loads(result.output)
        assert data["fields"]["Custom.MyField"] == "val"
        mock_fields.assert_called_once_with(12345, field_names=None)

    @patch("cli_anything.azdo.core.workitems.get_workitem_fields")
    def test_workitem_fields_with_name_filter(self, mock_fields):
        """workitem fields --name filters to specific fields."""
        mock_fields.return_value = {
            "id": 12345,
            "fields": {"Custom.MyField": "val"},
        }
        result = self.runner.invoke(cli, [
            "--json", "workitem", "fields", "12345",
            "--name", "Custom.MyField",
        ])
        assert result.exit_code == 0
        mock_fields.assert_called_once_with(12345, field_names=("Custom.MyField",))

    @patch("cli_anything.azdo.core.comments.list_comments")
    def test_comment_list_command(self, mock_list):
        """comment list displays comments."""
        mock_list.return_value = {
            "count": 1,
            "comments": [{
                "id": 1,
                "author": "Dave Arthur",
                "author_email": "dave@test.com",
                "date": "2026-01-01T12:00:00Z",
                "text": "<p>Hello</p>",
                "text_plain": "Hello",
            }],
        }
        result = self.runner.invoke(cli, ["comment", "list", "12345"])
        assert result.exit_code == 0
        assert "Dave Arthur" in result.output
        mock_list.assert_called_once_with(12345)

    @patch("cli_anything.azdo.core.wiql.get_my_workitems")
    def test_query_mine_command(self, mock_mine):
        """query mine lists current user's active items."""
        mock_mine.return_value = [
            {"id": 100, "url": "https://dev.azure.com/test/_apis/wit/workItems/100"},
            {"id": 200, "url": "https://dev.azure.com/test/_apis/wit/workItems/200"},
        ]
        result = self.runner.invoke(cli, ["query", "mine"])
        assert result.exit_code == 0
        assert "2" in result.output  # "2 work item(s)"
        mock_mine.assert_called_once()

    def test_workitem_fields_shows_in_help(self):
        """workitem subcommand help lists 'fields' command."""
        result = self.runner.invoke(cli, ["workitem", "--help"])
        assert result.exit_code == 0
        assert "fields" in result.output


class TestCommentAddCli:
    """Test the comment add command reads from a markdown file."""

    def setup_method(self):
        self.runner = CliRunner()

    @patch("cli_anything.azdo.core.comments.add_comment")
    def test_comment_add_reads_file(self, mock_add):
        """comment add reads markdown from a file path."""
        mock_add.return_value = {
            "id": 1,
            "author": "Dave",
            "author_email": "dave@test.com",
            "date": "2026-01-01T12:00:00Z",
            "text": "<p>Hello <strong>world</strong></p>",
            "text_plain": "Hello world",
        }
        with tempfile.NamedTemporaryFile(mode="w", suffix=".md", delete=False) as f:
            f.write("Hello **world**\n\n- item one\n- item two\n")
            f.flush()
            try:
                result = self.runner.invoke(cli, ["comment", "add", "12345", f.name])
                assert result.exit_code == 0
                mock_add.assert_called_once()
                args, _ = mock_add.call_args
                assert args[0] == 12345
                # The markdown content should be passed through
                assert "Hello **world**" in args[1]
                assert "- item one" in args[1]
            finally:
                os.unlink(f.name)

    def test_comment_add_nonexistent_file_errors(self):
        """comment add with a nonexistent file shows an error."""
        result = self.runner.invoke(cli, ["comment", "add", "12345", "/tmp/no-such-file-abc123.md"])
        assert result.exit_code != 0

    @patch("cli_anything.azdo.core.comments.add_comment")
    def test_comment_add_reads_stdin_with_dash(self, mock_add):
        """comment add with '-' reads markdown from stdin."""
        mock_add.return_value = {
            "id": 2,
            "author": "Dave",
            "author_email": "dave@test.com",
            "date": "2026-01-01T12:00:00Z",
            "text": "<p>from stdin</p>",
            "text_plain": "from stdin",
        }
        result = self.runner.invoke(cli, ["comment", "add", "12345", "-"], input="from stdin\n")
        assert result.exit_code == 0
        mock_add.assert_called_once()
        args, _ = mock_add.call_args
        assert "from stdin" in args[1]


class TestUserSearchCli:
    """Test the user search CLI command."""

    def setup_method(self):
        self.runner = CliRunner()

    @patch("cli_anything.azdo.core.users.search_users")
    def test_user_search_json_output(self, mock_search):
        mock_search.return_value = [
            {"id": "abc-123", "display_name": "John Doe", "email": "john.doe@example.com"},
        ]
        result = self.runner.invoke(cli, ["--json", "user", "search", "John"])
        assert result.exit_code == 0
        data = json.loads(result.output)
        assert len(data) == 1
        assert data[0]["display_name"] == "John Doe"

    @patch("cli_anything.azdo.core.users.search_users")
    def test_user_search_human_output(self, mock_search):
        mock_search.return_value = [
            {"id": "abc-123", "display_name": "John Doe", "email": "john.doe@example.com"},
            {"id": "def-456", "display_name": "John Smith", "email": "john.smith@example.com"},
        ]
        result = self.runner.invoke(cli, ["user", "search", "John"])
        assert result.exit_code == 0
        assert "John Doe" in result.output
        assert "john.doe@example.com" in result.output
        assert "2 user(s) found" in result.output

    @patch("cli_anything.azdo.core.users.search_users")
    def test_user_search_no_results(self, mock_search):
        mock_search.return_value = []
        result = self.runner.invoke(cli, ["user", "search", "Nobody"])
        assert result.exit_code == 0
        assert "No users found" in result.output


class TestWorkitemUpdateWithResolve:
    """Test that workitem update --assigned-to resolves names."""

    def setup_method(self):
        self.runner = CliRunner()

    @patch("cli_anything.azdo.core.workitems.update_workitem")
    @patch("cli_anything.azdo.core.users.resolve_user")
    def test_assigned_to_resolves_name(self, mock_resolve, mock_update):
        mock_resolve.return_value = "john.doe@example.com"
        mock_update.return_value = {"id": 35497, "assigned_to": "John Doe"}
        result = self.runner.invoke(cli, [
            "workitem", "update", "35497", "--assigned-to", "John Doe",
        ])
        assert result.exit_code == 0
        mock_resolve.assert_called_once_with("John Doe")
        mock_update.assert_called_once_with(35497, {"System.AssignedTo": "john.doe@example.com"})

    @patch("cli_anything.azdo.core.users.resolve_user")
    def test_assigned_to_ambiguous_shows_error(self, mock_resolve):
        mock_resolve.side_effect = RuntimeError(
            "Multiple users found matching 'John'. Be more specific:\n"
            "  - John Doe <john.doe@example.com>\n"
            "  - John Smith <john.smith@example.com>"
        )
        result = self.runner.invoke(cli, [
            "workitem", "update", "35497", "--assigned-to", "John",
        ])
        assert result.exit_code != 0
        assert "Multiple users found" in result.output
