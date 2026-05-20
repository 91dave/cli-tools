"""Tests for users module — identity search and resolution."""

from unittest.mock import patch, MagicMock

import pytest

from cli_anything.azdo.core.users import (
    search_users,
    resolve_user,
)


# ── Sample API responses ─────────────────────────────────────────

SAMPLE_IDENTITY_RESPONSE = {
    "results": [
        {
            "queryToken": "John",
            "identities": [
                {
                    "entityId": "abc-123",
                    "localDirectory": "aad",
                    "displayName": "John Doe",
                    "signInAddress": "john.doe@example.com",
                    "entityType": "User",
                },
                {
                    "entityId": "def-456",
                    "localDirectory": "aad",
                    "displayName": "John Smith",
                    "signInAddress": "john.smith@example.com",
                    "entityType": "User",
                },
            ],
        }
    ]
}

SAMPLE_SINGLE_MATCH_RESPONSE = {
    "results": [
        {
            "queryToken": "john.doe",
            "identities": [
                {
                    "entityId": "abc-123",
                    "localDirectory": "aad",
                    "displayName": "John Doe",
                    "signInAddress": "john.doe@example.com",
                    "entityType": "User",
                },
            ],
        }
    ]
}

SAMPLE_EMPTY_RESPONSE = {
    "results": [
        {
            "queryToken": "zzzzz",
            "identities": [],
        }
    ]
}


# ── TestSearchUsers ──────────────────────────────────────────────

class TestSearchUsers:

    @patch("cli_anything.azdo.core.users.api_post")
    def test_search_returns_flattened_results(self, mock_post):
        mock_post.return_value = SAMPLE_IDENTITY_RESPONSE
        results = search_users("John")
        assert len(results) == 2
        assert results[0]["display_name"] == "John Doe"
        assert results[0]["email"] == "john.doe@example.com"
        assert results[1]["display_name"] == "John Smith"
        assert results[1]["email"] == "john.smith@example.com"

    @patch("cli_anything.azdo.core.users.api_post")
    def test_search_sends_correct_payload(self, mock_post):
        mock_post.return_value = SAMPLE_EMPTY_RESPONSE
        search_users("John")
        call_args = mock_post.call_args
        assert call_args[0][0] == "/IdentityPicker/Identities"
        payload = call_args[1]["data"]
        assert payload["query"] == "John"
        assert "user" in payload["identityTypes"]
        assert call_args[1]["use_project"] is False

    @patch("cli_anything.azdo.core.users.api_post")
    def test_search_empty_results(self, mock_post):
        mock_post.return_value = SAMPLE_EMPTY_RESPONSE
        results = search_users("zzzzz")
        assert results == []

    @patch("cli_anything.azdo.core.users.api_post")
    def test_search_filters_non_user_entities(self, mock_post):
        mock_post.return_value = {
            "results": [
                {
                    "queryToken": "team",
                    "identities": [
                        {
                            "entityId": "group-1",
                            "localDirectory": "aad",
                            "displayName": "John's Team",
                            "signInAddress": None,
                            "entityType": "Group",
                        },
                        {
                            "entityId": "user-1",
                            "localDirectory": "aad",
                            "displayName": "John Doe",
                            "signInAddress": "john.doe@example.com",
                            "entityType": "User",
                        },
                    ],
                }
            ]
        }
        results = search_users("team")
        assert len(results) == 1
        assert results[0]["display_name"] == "John Doe"


# ── TestResolveUser ──────────────────────────────────────────────

class TestResolveUser:

    @patch("cli_anything.azdo.core.users.search_users")
    def test_resolve_returns_email_if_input_looks_like_email(self, mock_search):
        """If input already contains @, return it as-is without searching."""
        result = resolve_user("john.doe@example.com")
        mock_search.assert_not_called()
        assert result == "john.doe@example.com"

    @patch("cli_anything.azdo.core.users.search_users")
    def test_resolve_single_match_returns_email(self, mock_search):
        mock_search.return_value = [
            {"display_name": "John Doe", "email": "john.doe@example.com", "id": "abc-123"},
        ]
        result = resolve_user("John Doe")
        assert result == "john.doe@example.com"

    @patch("cli_anything.azdo.core.users.search_users")
    def test_resolve_no_matches_raises(self, mock_search):
        mock_search.return_value = []
        with pytest.raises(RuntimeError, match="No users found matching"):
            resolve_user("Nobody Real")

    @patch("cli_anything.azdo.core.users.search_users")
    def test_resolve_multiple_matches_raises_with_suggestions(self, mock_search):
        mock_search.return_value = [
            {"display_name": "John Doe", "email": "john.doe@example.com", "id": "abc-123"},
            {"display_name": "John Smith", "email": "john.smith@example.com", "id": "def-456"},
        ]
        with pytest.raises(RuntimeError, match="Multiple users found") as exc_info:
            resolve_user("John")
        # Should include the names/emails in the error for disambiguation
        assert "John Doe" in str(exc_info.value)
        assert "John Smith" in str(exc_info.value)

    @patch("cli_anything.azdo.core.users.search_users")
    def test_resolve_exact_display_name_match_preferred(self, mock_search):
        """If one result exactly matches the query (case-insensitive), use it."""
        mock_search.return_value = [
            {"display_name": "John Doe", "email": "john.doe@example.com", "id": "abc-123"},
            {"display_name": "John Doe-Smith", "email": "john.doe-smith@example.com", "id": "ghi-789"},
        ]
        result = resolve_user("John Doe")
        assert result == "john.doe@example.com"

    @patch("cli_anything.azdo.core.users._get_current_user_email")
    def test_resolve_at_me_resolves_to_current_user(self, mock_current):
        """@Me resolves to the current authenticated user's email."""
        mock_current.return_value = "dave@example.com"
        result = resolve_user("@Me")
        mock_current.assert_called_once()
        assert result == "dave@example.com"

    @patch("cli_anything.azdo.core.users._get_current_user_email")
    def test_resolve_at_me_case_insensitive(self, mock_current):
        """@me (lowercase) also resolves to the current user."""
        mock_current.return_value = "dave@example.com"
        result = resolve_user("@me")
        assert result == "dave@example.com"
