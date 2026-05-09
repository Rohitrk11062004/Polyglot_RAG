import re

from src.core.contracts import Chunk, ConstraintSpec, LocalizationResult
from src.core.settings import settings
from src.features.citations.verifier import CitationVerifier
from src.features.generation.llm_client import LLMClient
from src.features.generation.prompt_builder import build_prompt
from src.features.localization.localizer import Localizer
from src.features.reliability.engine import ReliabilityEngine
from src.core.logger import clip_text, log_event


class GenerationService:
    def __init__(self) -> None:
        self.llm = LLMClient()
        self.reliability = ReliabilityEngine()
        self.verifier = CitationVerifier()
        self.localizer = Localizer()

    def generate(
        self,
        query: str,
        chunks: list[Chunk],
        target_lang: str = "en",
        constraints: ConstraintSpec | None = None,
        memory_context: str = "",
        methodology: str | None = None,
        llm_provider: str | None = None,
    ) -> dict:
        llm_client = self.llm if not llm_provider else LLMClient(provider_override=llm_provider)
        localizer = self.localizer if not llm_provider else Localizer(provider_override=llm_provider)
        use_llm = settings.effective_use_llm_answer(methodology)
        log_event(
            "generation_started",
            target_lang=target_lang,
            chunks_count=len(chunks),
            has_constraints=constraints is not None,
            memory_context_chars=len(memory_context or ""),
            methodology=methodology or "hype",
            use_llm_answer=use_llm,
        )
        effective_constraints = self._resolve_constraints(query, constraints)
        if not use_llm:
            fallback = chunks[0].text if chunks else "No context available."
            reliability = self.reliability.run(
                fallback,
                effective_constraints or ConstraintSpec(min_word_count=1, max_word_count=300),
                context=query,
            )
            citation = self.verifier.verify(reliability.final_output, chunks)
            localized = self.localizer.translate(reliability.final_output, target_lang)
            log_event(
                "generation_completed_fallback",
                citation_passed=citation.passed,
                reliability_passed=reliability.passed,
                drift_score=localized.drift_score,
                answer_preview=clip_text(localized.text if citation.passed else reliability.final_output, settings.log_payload_preview_chars),
            )
            return {
                "answer": localized.text if citation.passed else reliability.final_output,
                "reliability": reliability,
                "citation": citation,
                "localization": localized,
            }
        requested_lang = (target_lang or "en").strip().lower()
        direct_lang = "en" if requested_lang.startswith("en") else requested_lang
        prompt = build_prompt(query, chunks, memory_context=memory_context, answer_lang=direct_lang)
        draft = llm_client.generate(prompt)
        draft = self._enforce_unique_questions_if_requested(query, draft, direct_lang, llm_client=llm_client)
        spec = effective_constraints or ConstraintSpec(
            min_word_count=int(settings.default_answer_min_word_count),
            max_word_count=int(settings.default_answer_max_word_count),
        )
        reliability = self.reliability.run(draft, spec, context=query)
        citation = self.verifier.verify(reliability.final_output, chunks)
        final_text = reliability.final_output
        question_requested = self._requested_question_count(query)
        unique_question_count = len(self._dedupe_questions(self._extract_questions(draft))) if question_requested >= 3 else 0
        if not citation.passed and direct_lang == "en":
            final_text = self.verifier.restitch_supported_only(final_text, citation.unsupported_claims)
            citation = self.verifier.verify(final_text, chunks)
            # Preserve structural constraints after citation restitch.
            reliability = self.reliability.run(final_text, spec, context=query)
            final_text = reliability.final_output
        if direct_lang == "en":
            localized = localizer.translate(final_text, "en")
        else:
            # We already generated directly in the requested language, so skip EN->target translation.
            localized = LocalizationResult(
                text=final_text,
                target_lang=direct_lang,
                drift_score=1.0,
                passed=True,
                retries=0,
            )
            localized = self._enforce_native_script_once(localized, llm_client=llm_client)
        log_event(
            "generation_completed",
            target_lang=direct_lang,
            citation_passed=citation.passed,
            reliability_passed=reliability.passed,
            drift_score=localized.drift_score,
            answer_preview=clip_text(localized.text if citation.passed else final_text, settings.log_payload_preview_chars),
        )
        answer_text = localized.text if citation.passed or direct_lang != "en" else final_text
        debug: dict[str, object] = {
            "requested_language": direct_lang,
            "citation_passed": citation.passed,
            "citation_faithfulness_score": citation.faithfulness_score,
            "reliability_passed": reliability.passed,
            "script_rewrite_retries": localized.retries,
        }
        if question_requested >= 3:
            debug["requested_question_count"] = question_requested
            debug["unique_question_count"] = unique_question_count
            debug["uniqueness_enforced"] = True
        return {
            "answer": answer_text,
            "reliability": reliability,
            "citation": citation,
            "localization": localized,
            "debug": debug,
        }

    def _resolve_constraints(self, query: str, constraints: ConstraintSpec | None) -> ConstraintSpec:
        spec = constraints or ConstraintSpec(min_word_count=5, max_word_count=300)
        requested_min = self._requested_min_words(query)
        if requested_min is None:
            return spec
        if spec.exact_word_count is not None:
            return spec
        # Honor user detail intent while preserving existing upper bound safety.
        min_words = max(spec.min_word_count, requested_min)
        max_words = max(spec.max_word_count, min_words + 40)
        return ConstraintSpec(
            exact_word_count=spec.exact_word_count,
            min_word_count=min_words,
            max_word_count=max_words,
            required_item_count=spec.required_item_count,
            required_sections=spec.required_sections,
            format_type=spec.format_type,
        )

    @staticmethod
    def _requested_min_words(query: str) -> int | None:
        q = (query or "").lower()
        if not q:
            return None
        at_least = re.search(r"(?:at\s+least|min(?:imum)?)[^\d]{0,12}(\d{2,4})\s+words?", q)
        if at_least:
            try:
                return max(40, min(1200, int(at_least.group(1))))
            except Exception:
                return None
        if re.search(r"\b(long|lengthy|detailed|in[-\s]?depth|comprehensive|elaborate)\b", q):
            return 140
        return None

    def _enforce_unique_questions_if_requested(self, query: str, draft: str, lang: str, llm_client: LLMClient | None = None) -> str:
        requested = self._requested_question_count(query)
        if requested < 3:
            return draft
        if not self._is_question_list_only_request(query):
            # Mixed intents such as "explain X and generate N questions" should retain explanation.
            return draft

        ql = (query or "").lower()
        scenario_mode = "scenario" in ql

        # Step 1: rewrite once with explicit aspect coverage for diversity.
        aspect_seeds = self._scenario_aspect_seeds(requested) if scenario_mode else self._aspect_seeds(requested)
        scenario_rules = ""
        if scenario_mode:
            scenario_rules = (
                "Scenario constraints:\n"
                "1) Every item must be a scenario question (start with 'Scenario:' or 'Given').\n"
                "2) Include at least two concrete entities (e.g., exchange/queue/binding key/consumer/ack behavior).\n"
                "3) Ask about an outcome/diagnosis/fix, not a definition.\n"
            )
        rewrite_prompt = (
            f"Rewrite into exactly {requested} DISTINCT questions in language '{lang}'.\n"
            "Rules:\n"
            "1) No preface, no explanation, only numbered questions.\n"
            "2) Every question must target a different aspect.\n"
            "3) Keep all questions grounded on the same uploaded context/topic.\n"
            "4) Do not repeat or paraphrase prior items.\n"
            f"{scenario_rules}\n"
            f"Original user request:\n{query}\n\n"
            "Target aspects:\n"
            + "\n".join(f"{idx + 1}. {aspect}" for idx, aspect in enumerate(aspect_seeds))
            + f"\n\nDraft to improve:\n{draft}"
        )
        rewritten = self._safe_generate(rewrite_prompt, llm_client=llm_client)
        candidates = self._extract_questions(rewritten or draft)
        unique = self._dedupe_questions(candidates)

        # Step 2: if still short, refill only missing count using uncovered aspects.
        if len(unique) < requested:
            missing = requested - len(unique)
            seed = "\n".join(f"{idx + 1}. {q}" for idx, q in enumerate(unique[: max(1, min(12, len(unique)))]))
            remaining_aspects = aspect_seeds[len(unique) : requested] or [f"unique aspect {i + 1}" for i in range(missing)]
            refill_prompt = (
                f"Generate exactly {missing} NEW and DISTINCT questions in language '{lang}'.\n"
                "Rules:\n"
                "1) Do not repeat or paraphrase any existing question.\n"
                "2) Keep all questions grounded on the same uploaded context/topic.\n"
                "3) Return one question per line.\n"
                "4) Questions must be concrete and varied.\n"
                "5) Cover the requested remaining aspects, one aspect per question.\n\n"
                + (
                    "6) Every question must be scenario-based (start with 'Scenario:' or 'Given') and ask about an outcome.\n\n"
                    if scenario_mode
                    else ""
                )
                + f"Existing questions (must avoid):\n{seed}\n\n"
                "Remaining aspects to cover:\n"
                + "\n".join(f"{idx + 1}. {aspect}" for idx, aspect in enumerate(remaining_aspects))
                + "\n\n"
                f"Original user request:\n{query}"
            )
            refill = self._safe_generate(refill_prompt, llm_client=llm_client)
            unique = self._dedupe_questions(unique + self._extract_questions(refill))

        if len(unique) >= requested:
            return "\n".join(f"{i + 1}. {q}" for i, q in enumerate(unique[:requested]))
        return draft

    @staticmethod
    def _requested_question_count(query: str) -> int:
        q = (query or "").lower()
        if "question" not in q and "questions" not in q:
            return 0
        m = re.search(r"\b(\d{1,3})\b", q)
        if not m:
            return 0
        try:
            return int(m.group(1))
        except Exception:
            return 0

    @staticmethod
    def _is_question_list_only_request(query: str) -> bool:
        q = (query or "").lower()
        if "question" not in q and "questions" not in q:
            return False
        # If explanation intent is present, do not collapse output to question-only list.
        explanation_markers = (
            "explain",
            "explanation",
            "describe",
            "detail",
            "details",
            "about",
            "overview",
            "summary",
            "తెలుగులో",
            "cheppu",
            "gurinchi",
            "vivarinchu",
        )
        return not any(marker in q for marker in explanation_markers)

    @staticmethod
    def _extract_questions(text: str) -> list[str]:
        lines = [ln.strip() for ln in (text or "").splitlines() if ln.strip()]
        out: list[str] = []
        for line in lines:
            cleaned = re.sub(r"^\s*\d+[\).\-\:]\s*", "", line).strip(" -\t")
            if not cleaned:
                continue
            out.append(cleaned)
        if not out and text:
            # Fallback: split long paragraphs by punctuation.
            out = [s.strip() for s in re.split(r"[?\n]+", text) if s.strip()]
        return out

    @classmethod
    def _dedupe_questions(cls, questions: list[str]) -> list[str]:
        unique: list[str] = []
        for q in questions:
            if not q:
                continue
            if all(cls._question_similarity(q, kept) < 0.65 for kept in unique):
                unique.append(q)
        return unique

    @staticmethod
    def _question_similarity(a: str, b: str) -> float:
        def norm(s: str) -> str:
            s = s.lower()
            s = re.sub(r"[^\w\s]", " ", s, flags=re.UNICODE)
            s = re.sub(r"\s+", " ", s).strip()
            return s

        def trigrams(s: str) -> set[str]:
            if len(s) < 3:
                return {s} if s else set()
            return {s[i : i + 3] for i in range(len(s) - 2)}

        na, nb = norm(a), norm(b)
        ga, gb = trigrams(na), trigrams(nb)
        if not ga or not gb:
            return 0.0
        inter = len(ga & gb)
        return (2.0 * inter) / (len(ga) + len(gb))

    @staticmethod
    def _safe_text(text: str) -> str:
        return (text or "").strip()

    def _safe_generate(self, prompt: str, llm_client: LLMClient | None = None) -> str:
        try:
            client = llm_client or self.llm
            return self._safe_text(client.generate(prompt))
        except Exception as e:
            log_event("question_uniqueness_generation_failed", error=str(e))
            return ""

    @staticmethod
    def _aspect_seeds(n: int) -> list[str]:
        base = [
            "definition",
            "objective",
            "overall workflow",
            "semantic retrieval",
            "lexical retrieval",
            "hybrid fusion",
            "ranking stability",
            "reliability checks",
            "citation grounding",
            "indexing pipeline",
            "chunking strategy",
            "embedding behavior",
            "error handling",
            "latency optimization",
            "accuracy tradeoffs",
            "limitations",
            "evaluation metrics",
            "deployment concerns",
            "monitoring/observability",
            "future improvements",
        ]
        if n <= len(base):
            return base[:n]
        return base + [f"additional unique angle {i + 1}" for i in range(n - len(base))]

    @staticmethod
    def _scenario_aspect_seeds(n: int) -> list[str]:
        base = [
            "routing outcome with a specific routing key",
            "misconfiguration: wrong binding key or exchange type",
            "multiple queues bound: which consumers receive what",
            "durability/auto-delete implications during restart",
            "ack/requeue: what happens on consumer failure",
            "dead-lettering: where does a rejected message go",
            "ordering/throughput: burst traffic and backpressure",
            "idempotency: duplicate delivery handling",
            "permissions: publish vs consume failures",
            "observability: what logs/metrics confirm routing",
        ]
        if n <= len(base):
            return base[:n]
        return base + [f"additional scenario angle {i + 1}" for i in range(n - len(base))]

    def _enforce_native_script_once(self, localized: LocalizationResult, llm_client: LLMClient | None = None) -> LocalizationResult:
        lang = (localized.target_lang or "").lower()
        text = localized.text or ""
        if lang not in {"hi", "te"}:
            return localized

        def _script_ratio(s: str, lo: str, hi: str) -> float:
            if not s:
                return 0.0
            letters = [c for c in s if c.isalpha()]
            if not letters:
                return 0.0
            in_script = sum(1 for c in letters if lo <= c <= hi)
            return in_script / max(len(letters), 1)

        threshold = 0.55
        if lang == "hi":
            ratio = _script_ratio(text, "\u0900", "\u097F")
            log_event("script_enforcement_check", lang=lang, ratio=ratio, threshold=threshold)
            if ratio >= threshold:
                return localized
            rewritten = text
            rewritten_once = self._safe_generate(
                "Rewrite the following answer in Hindi.\n"
                "STRICT RULES:\n"
                "1) Use only Devanagari script letters for Hindi words.\n"
                "2) Do NOT use Roman Hindi (e.g., 'hai', 'kya').\n"
                "3) Keep meaning unchanged.\n"
                "4) Output Hindi in Devanagari only, no English words unless unavoidable.\n"
                "5) No greeting, salutation, or preamble—start with the same substantive content.\n"
                "Return only the rewritten answer.\n\n"
                f"{rewritten}",
                llm_client=llm_client,
            )
            if rewritten_once:
                rewritten = rewritten_once
            log_event(
                "script_enforcement_applied",
                lang=lang,
                before_ratio=ratio,
                after_ratio=_script_ratio(rewritten, "\u0900", "\u097F"),
            )
            return LocalizationResult(
                text=rewritten or text,
                target_lang=localized.target_lang,
                drift_score=localized.drift_score,
                passed=localized.passed,
                retries=localized.retries + 1,
            )

        ratio = _script_ratio(text, "\u0C00", "\u0C7F")
        log_event("script_enforcement_check", lang=lang, ratio=ratio, threshold=threshold)
        if ratio >= threshold:
            return localized
        rewritten = self._safe_generate(
            "Rewrite the following answer in Telugu.\n"
            "STRICT RULES:\n"
            "1) Use Telugu script only.\n"
            "2) Do not use Roman Telugu.\n"
            "3) Keep meaning unchanged.\n"
            "4) No greeting or preamble—start with the substantive content.\n"
            "Return only the rewritten answer.\n\n"
            f"{text}",
            llm_client=llm_client,
        )
        rewritten_ratio = _script_ratio(rewritten or text, "\u0C00", "\u0C7F")
        if rewritten_ratio < threshold:
            # Second, stronger pass for models that still output transliteration.
            rewritten_twice = self._safe_generate(
                "You are a strict Telugu normalizer.\n"
                "Convert the following answer into natural Telugu written ONLY in Telugu Unicode script.\n"
                "HARD RULES:\n"
                "1) Absolutely no Roman-script Telugu words.\n"
                "2) Keep the exact meaning and all factual claims unchanged.\n"
                "3) Preserve list structure if present.\n"
                "4) Do not add greeting, disclaimer, or extra explanation.\n"
                "Return only the final Telugu-script answer.\n\n"
                f"{rewritten or text}",
                llm_client=llm_client,
            )
            if rewritten_twice:
                rewritten = rewritten_twice
                rewritten_ratio = _script_ratio(rewritten, "\u0C00", "\u0C7F")
        log_event(
            "script_enforcement_applied",
            lang=lang,
            before_ratio=ratio,
            after_ratio=rewritten_ratio,
        )
        return LocalizationResult(
            text=rewritten or text,
            target_lang=localized.target_lang,
            drift_score=localized.drift_score,
            passed=localized.passed,
            retries=localized.retries + 1,
        )

