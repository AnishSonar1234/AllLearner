"""AI Career Assistant with an optional LLM and a deterministic fallback."""

from __future__ import annotations

import asyncio
import json
import logging
import re
from collections.abc import AsyncIterator

import httpx

from app.core.config import Settings
from app.core.metrics import metrics
from app.schemas.assistant import AssistantChatRequest, AssistantContext

logger = logging.getLogger(__name__)

DISCLAIMER = (
    "Guidance is educational and based on your profile. It is not a guarantee of "
    "employment, salary or hiring outcomes."
)

SUGGESTED_PROMPTS = [
    "How can I improve my resume for my target role?",
    "What skills should I learn next?",
    "Build me a 4-week job search plan",
    "How should I prepare for interviews?",
]

SYSTEM_PROMPT = """You are AI Career Compass, a pragmatic career coach for students and early-career professionals.
Rules:
- Be specific, encouraging and concise (max ~250 words).
- Use plain text with short paragraphs and bullet points starting with "- ".
- Never invent the user's experience; work only from the context provided.
- Do not guarantee jobs, salaries or timelines.
- Prefer concrete next actions the person can take this week.
- If the question is outside careers, gently redirect to career guidance.
"""


def _context_line(context: AssistantContext) -> str:
    parts = []
    if context.target_role:
        parts.append(f"Target role: {context.target_role}.")
    if context.skills:
        parts.append(f"Current skills: {', '.join(context.skills[:15])}.")
    if context.recent_resume_score is not None:
        parts.append(f"Latest resume ATS score: {context.recent_resume_score}/100.")
    return " ".join(parts) or "No profile context yet."


def _guided_reply(message: str, context: AssistantContext) -> str:
    text = message.lower()
    role = context.target_role or "your target role"
    skills = ", ".join(context.skills[:6]) if context.skills else "the skills you already have"

    if re.search(r"\b(hi|hello|hey|start|help)\b", text) and len(text.split()) <= 6:
        return (
            f"Hi! I'm your career compass. I can help you tighten your resume, choose the next "
            f"skills to learn, plan a job search, and prepare for interviews.\n\n"
            f"You are currently aiming at {role}. Tell me what feels most urgent, or pick one of "
            f"the suggested prompts below."
        )

    if re.search(r"(resume|cv|ats|application)", text):
        score = context.recent_resume_score
        score_line = (
            f"Your latest ATS score is {score}/100. "
            if score is not None
            else "If you have not uploaded a resume yet, run the Resume Analyzer first. "
        )
        return (
            f"{score_line}Here is a focused resume pass for {role}:\n\n"
            f"- Put a 2-3 line summary at the top that names {role} and your strongest proof.\n"
            f"- Keep one Skills section with the exact keywords from job posts.\n"
            f"- Rewrite bullets as action + what you built + measurable result.\n"
            f"- Trim anything older than ~5 years that does not support your target role.\n"
            f"- Add links to GitHub, a portfolio or case studies.\n\n"
            f"Your current strengths include {skills}. Make those visible in the top third of page one."
        )

    if re.search(r"(skill|learn|gap|course|study|roadmap)", text):
        return (
            f"For {role}, build depth in this order:\n\n"
            f"- Start with the one core skill that appears in most job posts.\n"
            f"- Apply it in a small project with a clear before/after outcome.\n"
            f"- Add testing, documentation and deployment so the work feels professional.\n"
            f"- Review the Skill Gap Analysis page to see exactly which requirements you already match.\n\n"
            f"Use your existing base ({skills}) as an advantage: connect each new skill to something "
            f"you can already do. Aim for one portfolio project that solves a real problem."
        )

    if re.search(r"(job|apply|search|hiring|internship|opening)", text):
        return (
            f"A practical 2-week job search sprint for {role}:\n\n"
            f"- Days 1-2: shortlist 15 roles that match at least 60% of your skills.\n"
            f"- Days 3-5: tailor your resume and a 60-word outreach note for the top 5.\n"
            f"- Days 6-9: ship or polish one portfolio project that proves your core skill.\n"
            f"- Days 10-12: apply to 5 roles per day and track them in the Calendar.\n"
            f"- Days 13-14: follow up, ask for feedback, and review your conversion rate.\n\n"
            f"Quality beats volume. Two tailored applications usually beat twenty generic ones."
        )

    if re.search(r"(interview|star|behavioral|technical round)", text):
        return (
            "Interview preparation that actually compounds:\n\n"
            "- Build 6 STAR stories: conflict, failure, leadership, ambiguity, impact and learning.\n"
            "- For each story, state the situation, your specific action, and a measurable result.\n"
            f"- Prepare 2 project deep-dives that connect to {role}.\n"
            "- Practise out loud for 20 minutes, then record yourself once.\n"
            "- Prepare 3 thoughtful questions about the team, success metrics and growth.\n\n"
            "Rehearse the first 90 seconds of your introduction until it feels natural, not memorised."
        )

    if re.search(r"(salary|offer|negotiat|compensation|pay)", text):
        return (
            "Negotiation basics:\n\n"
            "- Research a range from at least three sources and write down your target and walk-away point.\n"
            "- Let the employer state a range first when possible.\n"
            "- Negotiate the whole package: base, bonus, learning budget, flexibility and start date.\n"
            "- Use evidence, not emotion: market data plus the scope and impact of the role.\n"
            "- Ask for the offer in writing and take 24 hours before responding.\n\n"
            "Be collaborative. A good negotiation is not a confrontation; it is a joint problem-solving conversation."
        )

    if re.search(r"(network|linkedin|referral|mentor)", text):
        return (
            "Networking without feeling salesy:\n\n"
            f"- Share one useful insight about {role} every week.\n"
            "- Send short, specific messages: who you are, what you noticed, and one clear question.\n"
            "- Ask for a 15-minute conversation, not a job.\n"
            "- Follow up with a thank-you and a concrete update within a week.\n"
            "- Track conversations in your Calendar so nobody gets forgotten.\n\n"
            "A referral is a by-product of a real relationship, not the opening request."
        )

    return (
        f"Here is how I would move forward toward {role}:\n\n"
        f"- Make the goal concrete: pick one role and one proof-of-skill project.\n"
        f"- Check the Skill Gap Analysis page and choose the highest-priority gap.\n"
        f"- Spend this week turning that gap into a small, shippable outcome.\n"
        f"- Update your resume with the result, then target 5 well-matched roles.\n"
        f"- Review progress weekly and adjust based on responses, not vibes.\n\n"
        f"Your current skills ({skills}) are useful raw material. Tell me which step feels stuck "
        f"and I will break it down further."
    )


def _build_messages(request: AssistantChatRequest) -> list[dict[str, str]]:
    messages = [{"role": "system", "content": SYSTEM_PROMPT}]
    messages.append(
        {
            "role": "system",
            "content": "User context for this conversation: " + _context_line(request.context),
        }
    )
    for item in request.history[-10:]:
        messages.append({"role": item.role, "content": item.content})
    messages.append({"role": "user", "content": request.message})
    return messages


async def _llm_reply(
    request: AssistantChatRequest, settings: Settings
) -> str | None:
    if not settings.groq_api_key:
        return None

    messages = _build_messages(request)

    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(
                f"{settings.groq_base_url.rstrip('/')}/chat/completions",
                headers={
                    "Authorization": f"Bearer {settings.groq_api_key}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": settings.groq_model,
                    "messages": messages,
                    "temperature": 0.4,
                    "max_tokens": 700,
                },
            )
            response.raise_for_status()
            data = response.json()
            content = data["choices"][0]["message"]["content"]
            if isinstance(content, str) and content.strip():
                return content.strip()
    except Exception:  # noqa: BLE001 - never break chat because a provider is down
        logger.exception("LLM assistant call failed; falling back to guided mode")

    return None


async def get_assistant_reply(
    request: AssistantChatRequest, settings: Settings
) -> dict:
    reply = await _llm_reply(request, settings)
    mode = "ai" if reply else "guided"
    if not reply:
        reply = _guided_reply(request.message, request.context)
    metrics.record_assistant_reply(mode)

    return {
        "reply": reply,
        "mode": mode,
        "suggested_prompts": SUGGESTED_PROMPTS,
        "disclaimer": DISCLAIMER,
    }


def _format_sse(event: str, payload: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(payload)}\n\n"


def _chunk_text(text: str, words_per_chunk: int = 4) -> list[str]:
    tokens = re.findall(r"\S+\s*", text)
    if not tokens:
        return [text] if text else []
    return [
        "".join(tokens[index : index + words_per_chunk])
        for index in range(0, len(tokens), words_per_chunk)
    ]


async def stream_assistant_reply(
    request: AssistantChatRequest, settings: Settings
) -> AsyncIterator[str]:
    """Yield SSE events (`meta`, `delta`, `done`) for the career assistant."""
    if settings.groq_api_key:
        messages = _build_messages(request)
        emitted_any = False
        chunks: list[str] = []
        try:
            async with httpx.AsyncClient(timeout=60.0) as client:
                async with client.stream(
                    "POST",
                    f"{settings.groq_base_url.rstrip('/')}/chat/completions",
                    headers={
                        "Authorization": f"Bearer {settings.groq_api_key}",
                        "Content-Type": "application/json",
                    },
                    json={
                        "model": settings.groq_model,
                        "messages": messages,
                        "temperature": 0.4,
                        "max_tokens": 700,
                        "stream": True,
                    },
                ) as response:
                    response.raise_for_status()
                    async for line in response.aiter_lines():
                        if not line or not line.startswith("data:"):
                            continue
                        raw = line[5:].strip()
                        if raw == "[DONE]":
                            break
                        try:
                            payload = json.loads(raw)
                            delta = payload["choices"][0]["delta"].get("content")
                        except (ValueError, KeyError, IndexError, TypeError):
                            continue
                        if isinstance(delta, str) and delta:
                            if not emitted_any:
                                emitted_any = True
                                yield _format_sse(
                                    "meta",
                                    {
                                        "mode": "ai",
                                        "suggested_prompts": SUGGESTED_PROMPTS,
                                        "disclaimer": DISCLAIMER,
                                    },
                                )
                            chunks.append(delta)
                            yield _format_sse("delta", {"delta": delta})
        except Exception:  # noqa: BLE001 - fall back to guided mode if upstream fails
            logger.exception("Streaming LLM assistant call failed; falling back to guided mode")

        if emitted_any:
            full_reply = "".join(chunks).strip()
            metrics.record_assistant_reply("ai")
            yield _format_sse(
                "done",
                {
                    "reply": full_reply,
                    "mode": "ai",
                    "suggested_prompts": SUGGESTED_PROMPTS,
                    "disclaimer": DISCLAIMER,
                },
            )
            return

    guided = _guided_reply(request.message, request.context)
    metrics.record_assistant_reply("guided")
    yield _format_sse(
        "meta",
        {
            "mode": "guided",
            "suggested_prompts": SUGGESTED_PROMPTS,
            "disclaimer": DISCLAIMER,
        },
    )
    for chunk in _chunk_text(guided):
        yield _format_sse("delta", {"delta": chunk})
        await asyncio.sleep(0)
    yield _format_sse(
        "done",
        {
            "reply": guided,
            "mode": "guided",
            "suggested_prompts": SUGGESTED_PROMPTS,
            "disclaimer": DISCLAIMER,
        },
    )
