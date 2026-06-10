"""
app/services/gemini_service.py
───────────────────────────────
Integration with Google Gemini AI.
Provides structured calls for lead qualification and email generation.
Uses tenacity for automatic retry with exponential backoff.
"""
import json
import re
from typing import Optional
import google.generativeai as genai

from app.core.config import settings
from app.core.logging import logger
from app.services.retry import integration_retry


# Configure Gemini on module load
genai.configure(api_key=settings.GEMINI_API_KEY)


def _validate_gemini_api_key() -> None:
    """Fail fast when the Gemini API key is missing or clearly malformed."""
    api_key = (settings.GEMINI_API_KEY or "").strip()
    if not api_key:
        raise ValueError("GEMINI_API_KEY is not configured")
    if len(api_key) < 20:
        raise ValueError(
            "GEMINI_API_KEY is too short to be a valid Google AI Studio API key"
        )


def _get_model() -> genai.GenerativeModel:
    """Create a Gemini model instance with safety settings."""
    _validate_gemini_api_key()
    return genai.GenerativeModel(
        model_name=settings.GEMINI_MODEL,
        generation_config=genai.GenerationConfig(
            temperature=0.3,           # Lower = more consistent/factual
            top_p=0.95,
            max_output_tokens=2048,
        ),
    )


@integration_retry()
def qualify_lead(lead_data: dict) -> dict:
    """
    Use Gemini to qualify a lead using the BANT framework.

    Returns a dict with:
    - score: int (0-100)
    - category: str (HOT/WARM/COLD)
    - budget_score: int (0-25)
    - authority_score: int (0-25)
    - need_score: int (0-25)
    - timeline_score: int (0-25)
    - reasoning: str
    """
    prompt = f"""
You are an expert B2B Sales Development Representative (SDR) specializing in lead qualification.

Analyze this inbound lead using the BANT framework (Budget, Authority, Need, Timeline).

LEAD DATA:
- Name: {lead_data.get('first_name')} {lead_data.get('last_name')}
- Company: {lead_data.get('company')}
- Role: {lead_data.get('role', 'Unknown')}
- Team Size: {lead_data.get('team_size', 'Unknown')}
- Pain Point: {lead_data.get('pain_point', 'Not provided')}
- Budget: {lead_data.get('budget', 'Not provided')}
- Timeline: {lead_data.get('timeline', 'Not provided')}

SCORING CRITERIA (each 0-25 points):
- Budget (0-25): Can they pay? Specific budget = 25, vague = 10-15, none = 0
- Authority (0-25): Decision maker? C-level/VP = 25, Manager = 15, IC = 5
- Need (0-25): Clear pain? Specific problem = 25, vague need = 10, no need = 0
- Timeline (0-25): Ready to buy? < 1 month = 25, 1-3 months = 20, 3-6 = 10, unclear = 5

CATEGORY THRESHOLDS:
- HOT Lead: 75-100 points (high priority, book meeting immediately)
- WARM Lead: 50-74 points (good potential, nurture with personalized email)
- COLD Lead: 0-49 points (low priority, minimal outreach)

Return ONLY valid JSON in this exact format:
{{
  "score": <integer 0-100>,
  "category": "<HOT|WARM|COLD>",
  "budget_score": <integer 0-25>,
  "authority_score": <integer 0-25>,
  "need_score": <integer 0-25>,
  "timeline_score": <integer 0-25>,
  "reasoning": "<2-3 sentence explanation of the score>"
}}
"""
    model = _get_model()
    response = model.generate_content(prompt)

    # Parse JSON from response
    raw = response.text.strip()
    # Strip markdown code fences if present
    raw = re.sub(r"```json\s*|\s*```", "", raw).strip()

    result = json.loads(raw)
    logger.info(f"Lead qualified: score={result['score']} category={result['category']}")
    return result


@integration_retry()
def generate_outreach_email(lead_data: dict, score_data: dict, booking_url: str) -> dict:
    """
    Generate a personalized initial outreach email for a lead.

    Returns a dict with:
    - subject: str
    - body: str (HTML-compatible plain text)
    """
    category = score_data.get("category", "WARM")
    tone_map = {
        "HOT": "urgent and excited — they are a perfect fit, emphasize immediate value and book fast",
        "WARM": "warm and consultative — show empathy for their pain, invite a conversation",
        "COLD": "educational and low-pressure — share a relevant insight, no hard sell",
    }
    tone = tone_map.get(category, tone_map["WARM"])

    prompt = f"""
You are an elite B2B sales copywriter writing a personalized cold outreach email.

LEAD PROFILE:
- Name: {lead_data.get('first_name')} {lead_data.get('last_name')}
- Company: {lead_data.get('company')}
- Role: {lead_data.get('role', 'professional')}
- Team Size: {lead_data.get('team_size', 'unknown')} people
- Pain Point: {lead_data.get('pain_point', 'business challenges')}
- Budget: {lead_data.get('budget', 'not specified')}
- Timeline: {lead_data.get('timeline', 'not specified')}

LEAD SCORE: {score_data.get('score')}/100 ({category} Lead)
REASONING: {score_data.get('reasoning', '')}

TONE: {tone}

BOOKING LINK: {booking_url}

REQUIREMENTS:
1. Subject line: Compelling, specific, under 60 chars, personalized with company/pain point
2. Opening: Reference their specific pain point from the form (show you read it carefully)
3. Value proposition: 2-3 specific ways our AI Sales Follow-Up System solves their pain
4. Social proof: One brief, believable statement (e.g., "Teams like yours typically see X result")
5. Call to action: Invite them to book a 30-minute demo — include the booking link naturally
6. Closing: Warm, professional, not pushy
7. Length: 150-200 words max
8. DO NOT use generic phrases like "I hope this finds you well" or "reaching out to connect"
9. Write as if from a human sales rep, not a bot
10. Include the booking URL as a clickable text: [Book a 30-min demo here]({booking_url})

Return ONLY valid JSON:
{{
  "subject": "<email subject line>",
  "body": "<full email body as plain text with \\n for line breaks>"
}}
"""
    model = _get_model()
    response = model.generate_content(prompt)

    raw = response.text.strip()
    raw = re.sub(r"```json\s*|\s*```", "", raw).strip()

    result = json.loads(raw)
    logger.info(f"Generated outreach email subject='{result['subject']}'")
    return result


@integration_retry()
def generate_follow_up_email(
    lead_data: dict,
    sequence_number: int,
    context: Optional[str] = None,
) -> dict:
    """Generate a follow-up email for leads who haven't responded."""
    prompt = f"""
You are a B2B sales expert writing follow-up email #{sequence_number} for a lead who hasn't responded.

LEAD: {lead_data.get('first_name')} {lead_data.get('last_name')} at {lead_data.get('company')}
ROLE: {lead_data.get('role', 'professional')}
PAIN POINT: {lead_data.get('pain_point', 'business challenges')}
CONTEXT: {context or 'No previous response from lead'}
SEQUENCE: This is follow-up email #{sequence_number}

RULES:
- Follow-up #1: Short, add new value (stat, case study mention), restate CTA
- Follow-up #2: Even shorter, create light urgency, make it easy to reply with a simple "yes/no"
- Never be passive-aggressive or guilt-tripping
- Match the brevity of busy executives
- 80 words maximum

Return ONLY valid JSON:
{{
  "subject": "<subject, optionally starting with Re: from original>",
  "body": "<email body as plain text>"
}}
"""
    model = _get_model()
    response = model.generate_content(prompt)
    raw = response.text.strip()
    raw = re.sub(r"```json\s*|\s*```", "", raw).strip()
    result = json.loads(raw)
    logger.info(f"Generated follow-up #{sequence_number} for lead {lead_data.get('email')}")
    return result


@integration_retry()
def generate_post_meeting_email(
    lead_data: dict,
    outcome: str,
    notes: Optional[str],
) -> dict:
    """Generate a post-meeting follow-up based on the meeting outcome."""
    outcome_context = {
        "WON": "The meeting went extremely well. The lead is ready to move forward. Send a warm, celebratory next-steps email with onboarding information.",
        "LOST": "The lead decided not to proceed. Send a gracious, professional goodbye email leaving the door open for future.",
        "FOLLOW_UP": f"The lead is interested but needs more time/information. Meeting notes: {notes or 'Discussed product fit'}. Send a helpful follow-up addressing their specific questions.",
        "NO_SHOW": "The lead missed the meeting without notice. Send a brief, understanding email offering to reschedule.",
    }

    prompt = f"""
Write a post-meeting email for this scenario:

LEAD: {lead_data.get('first_name')} {lead_data.get('last_name')} at {lead_data.get('company')}
OUTCOME: {outcome}
SITUATION: {outcome_context.get(outcome, '')}
NOTES: {notes or 'None'}

Requirements:
- Professional and warm tone
- Specific next steps based on outcome
- 100-150 words
- Action-oriented

Return ONLY valid JSON:
{{
  "subject": "<subject line>",
  "body": "<email body as plain text>"
}}
"""
    model = _get_model()
    response = model.generate_content(prompt)
    raw = response.text.strip()
    raw = re.sub(r"```json\s*|\s*```", "", raw).strip()
    result = json.loads(raw)
    logger.info(f"Generated post-meeting email for outcome={outcome}")
    return result


@integration_retry()
def generate_reminder_email(
    lead_data: dict,
    meeting_details: dict,
    reminder_type: str,
) -> dict:
    """Generate meeting reminder emails (24h and 1h before)."""
    time_context = "tomorrow" if reminder_type == "24H" else "in 1 hour"

    prompt = f"""
Write a brief meeting reminder email.

RECIPIENT: {lead_data.get('first_name')} {lead_data.get('last_name')} at {lead_data.get('company')}
MEETING TIME: {time_context}
MEETING LINK: {meeting_details.get('meet_link', 'Link in calendar invite')}
SCHEDULED AT: {meeting_details.get('scheduled_at', 'See calendar')}

Requirements:
- Friendly and brief (under 80 words)
- Include the Google Meet link prominently
- Remind them what the meeting is about (product demo)
- No fluff

Return ONLY valid JSON:
{{
  "subject": "<reminder subject line>",
  "body": "<email body>"
}}
"""
    model = _get_model()
    response = model.generate_content(prompt)
    raw = response.text.strip()
    raw = re.sub(r"```json\s*|\s*```", "", raw).strip()
    result = json.loads(raw)
    return result


def verify_gemini_access() -> dict:
    """Run a minimal Gemini call for health diagnostics."""
    try:
        model = _get_model()
        response = model.generate_content(
            "Return only this JSON: {\"ok\": true}",
            generation_config=genai.GenerationConfig(
                temperature=0,
                max_output_tokens=64,
            ),
        )
        return {
            "success": True,
            "model": settings.GEMINI_MODEL,
            "response_preview": (response.text or "").strip()[:120],
        }
    except Exception as exc:
        logger.opt(exception=True).error("Gemini health check failed: {}", str(exc))
        return {
            "success": False,
            "model": settings.GEMINI_MODEL,
            "error": str(exc),
        }
