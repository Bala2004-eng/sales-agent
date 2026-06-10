"""
tests/test_api.py
──────────────────
Integration tests for FastAPI endpoints.
Uses httpx TestClient to test routes without running a server.
"""
import pytest
from fastapi.testclient import TestClient
from unittest.mock import patch, MagicMock


@pytest.fixture
def client():
    """FastAPI test client with mocked DB and external services."""
    from app.main import app
    with TestClient(app) as c:
        yield c


class TestHealthEndpoint:
    """Test the /health endpoint."""

    def test_health_returns_ok(self, client):
        response = client.get("/health")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "healthy"


class TestWebhookEndpoint:
    """Test the Google Form webhook."""

    @patch("app.api.webhooks.LeadRepository")
    @patch("app.api.webhooks.threading.Thread")
    def test_new_lead_returns_202(self, mock_thread, mock_repo_class, client):
        """New lead submission should return 202 Accepted."""
        mock_repo = MagicMock()
        mock_repo_class.return_value = mock_repo
        mock_repo.get_lead_by_email.return_value = None  # No existing lead

        mock_lead = MagicMock()
        mock_lead.id = 42
        mock_lead.first_name = "John"
        mock_lead.last_name = "Smith"
        mock_lead.email = "john@test.com"
        mock_lead.company = "Acme"
        mock_lead.role = "Manager"
        mock_lead.team_size = 45
        mock_lead.pain_point = "Lead tracking"
        mock_lead.budget = "$2k/mo"
        mock_lead.timeline = "3 months"
        mock_lead.source = "google_form"
        mock_repo.create_lead.return_value = mock_lead

        payload = {
            "first_name": "John",
            "last_name": "Smith",
            "email": "john@test.com",
            "company": "Acme Inc.",
            "role": "Sales Manager",
            "team_size": 45,
            "pain_point": "We lose track of leads",
            "budget": "$2,000/month",
            "timeline": "3 months",
        }

        response = client.post("/webhook/google-form", json=payload)
        assert response.status_code == 202
        data = response.json()
        assert data["success"] is True
        assert data["lead_id"] == 42

    @patch("app.api.webhooks.LeadRepository")
    def test_duplicate_email_returns_200_with_existing_id(self, mock_repo_class, client):
        """Duplicate email should return existing lead ID without creating new."""
        mock_repo = MagicMock()
        mock_repo_class.return_value = mock_repo
        existing_lead = MagicMock()
        existing_lead.id = 10
        mock_repo.get_lead_by_email.return_value = existing_lead

        payload = {
            "first_name": "Jane",
            "last_name": "Doe",
            "email": "existing@test.com",
            "company": "Test Corp",
        }

        response = client.post("/webhook/google-form", json=payload)
        assert response.status_code == 202
        data = response.json()
        assert data["success"] is False
        assert data["lead_id"] == 10

    def test_invalid_email_returns_422(self, client):
        """Invalid email format should return 422 Unprocessable Entity."""
        payload = {
            "first_name": "John",
            "last_name": "Smith",
            "email": "not-an-email",
            "company": "Acme",
        }
        response = client.post("/webhook/google-form", json=payload)
        assert response.status_code == 422


class TestMeetingOutcomeEndpoint:
    """Test the meeting outcome logging endpoint."""

    @patch("app.api.meetings.MeetingRepository")
    @patch("app.api.meetings.LeadRepository")
    @patch("app.api.meetings.threading.Thread")
    def test_log_outcome_triggers_pipeline(
        self, mock_thread, mock_lead_repo_class, mock_meeting_repo_class, client
    ):
        """Logging a meeting outcome should trigger post-meeting pipeline."""
        mock_meeting_repo = MagicMock()
        mock_meeting_repo_class.return_value = mock_meeting_repo

        mock_meeting = MagicMock()
        mock_meeting.lead_id = 1
        mock_meeting_repo.get_meeting_by_id.return_value = mock_meeting
        mock_meeting_repo.update_meeting_outcome.return_value = mock_meeting

        mock_lead_repo = MagicMock()
        mock_lead_repo_class.return_value = mock_lead_repo

        mock_lead = MagicMock()
        mock_lead.id = 1
        mock_lead.first_name = "John"
        mock_lead.last_name = "Smith"
        mock_lead.email = "john@test.com"
        mock_lead.company = "Acme"
        mock_lead.role = "Manager"
        mock_lead.team_size = 45
        mock_lead.pain_point = "Lead tracking"
        mock_lead.budget = "$2k"
        mock_lead.timeline = "3 months"
        mock_lead_repo.get_lead_by_id.return_value = mock_lead

        payload = {
            "meeting_id": 1,
            "outcome": "WON",
            "notes": "Great call, very interested!",
        }

        response = client.post("/meeting-outcome", json=payload)
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        assert data["follow_up_scheduled"] is True
