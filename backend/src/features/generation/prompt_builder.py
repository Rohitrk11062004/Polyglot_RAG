import re

from src.core.contracts import Chunk
from src.core.settings import settings


def build_prompt(query: str, chunks: list[Chunk], memory_context: str = "", answer_lang: str = "en") -> str:
    context = "\n\n".join(f"- {c.text}" for c in chunks[: settings.prompt_max_context_chunks])
    lang = (answer_lang or "en").strip()
    script_hint = ""
    if lang == "hi":
        script_hint = "Use Hindi in Devanagari script only. Do not use English."
    elif lang == "ta":
        script_hint = "Use Tamil script only. Do not use English."
    elif lang == "te":
        script_hint = "Use Telugu script only. Do not use English."

    q = (query or "").strip()
    ql = q.lower()
    is_question_request = ("question" in ql or "questions" in ql) and re.search(r"\b(\d{1,3})\b", ql) is not None
    is_scenario_request = "scenario" in ql

    if is_question_request:
        # Question-generation requests should not be answered as explanations.
        m = re.search(r"\b(\d{1,3})\b", ql)
        count = int(m.group(1)) if m else 5
        count = max(1, min(25, count))
        scenario_rules = ""
        if is_scenario_request:
            scenario_rules = (
                "Scenario constraints:\n"
                "- Each question must describe a concrete setup and ask what happens next (routing/outcome/diagnosis/fix).\n"
                "- Prefer naming entities from the context (e.g., exchange/queue/binding key/consumer).\n"
                "- Avoid definition-only phrasing like 'What is the purpose of...'.\n"
            )
        prompt = (
            f"Generate exactly {count} questions in {lang}, using ONLY the provided context.\n"
            "Rules:\n"
            "- Output only a numbered list of questions (1..N).\n"
            "- No preface, no explanations, no answers.\n"
            "- Each question must be grounded in the context; do not invent concepts not present.\n"
            "- Keep questions diverse (different aspects), avoid paraphrases.\n"
            f"{scenario_rules}"
            f"{script_hint}\n"
            f"Conversation memory (intent only):\n{memory_context}\n"
            f"User request:\n{q}\n"
            f"Context:\n{context}\n"
        )
        return prompt[: settings.prompt_max_context_chars]

    prompt = (
        f"Answer in {lang} using only provided context.\n"
        "Treat uploaded context chunks as the ONLY evidence source.\n"
        "Conversation memory is for intent continuity only, not factual evidence.\n"
        "If evidence is insufficient in context, say so clearly and specifically (what is missing) instead of guessing.\n"
        "Default to a complete, well-explained answer (not a shortcut). Be concise only if the user explicitly asks for a brief answer.\n"
        "Do not translate from another language first; write directly in the requested language.\n"
        "Start with the substantive answer immediately. Do not use greetings, salutations, thanks, "
        "or filler such as 'here are', 'below are', 'the following', or similar preambles.\n"
        f"{script_hint}\n"
        f"Conversation memory:\n{memory_context}\n"
        f"Question: {q}\n"
        f"Context:\n{context}\n"
    )
    return prompt[: settings.prompt_max_context_chars]

