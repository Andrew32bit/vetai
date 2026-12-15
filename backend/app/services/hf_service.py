"""
Groq API integration for veterinary chat and photo/lab analysis.
Models are configured in app/config.py (GROQ_CHAT_MODEL, GROQ_VISION_MODEL).
Fallback: Claude (CLAUDE_MODEL) on ANY Groq failure — rate limit, removed
model (404), outage. After a failure Groq is skipped for a cooldown period.
"""

import asyncio
import base64
import json
import re
import time
import logging
from groq import Groq
from app.config import get_settings
from app.services.alerting import send_alert

logger = logging.getLogger(__name__)


class AllProvidersDownError(Exception):
    """Raised when both Groq and Claude are unavailable."""
    pass

# Track Groq failure state to avoid repeated failed calls
_groq_chat_limited_until: float = 0
_groq_vision_limited_until: float = 0

GROQ_RATE_LIMIT_COOLDOWN = 300  # 429: Groq usually recovers within minutes
GROQ_ERROR_COOLDOWN = 600       # other failures (removed model, outage)
# Groq errors that will not succeed on retry (bad request, auth, missing model, too large)
_NON_RETRYABLE_STATUS = {400, 401, 403, 404, 413, 422}

CLAUDE_MAX_TOKENS = 8000  # adaptive thinking shares this budget with the answer
_CLAUDE_FALLBACK_BETA = "server-side-fallback-2026-07-01"


class ClaudeRefusalError(Exception):
    """Claude declined the request (stop_reason == "refusal")."""


def _is_rate_limit(e: Exception) -> bool:
    return getattr(e, "status_code", None) == 429 or "429" in str(e) or "rate_limit" in str(e).lower()

# Track which provider served the last request (for usage logging)
last_provider: str = "groq"


def _parse_json_response(text: str) -> dict | None:
    """Parse JSON from LLM response, handling ```json``` blocks."""
    # Remove markdown code blocks
    cleaned = re.sub(r'```json\s*', '', text)
    cleaned = re.sub(r'```\s*', '', cleaned)
    try:
        match = re.search(r'\{.*\}', cleaned, re.DOTALL)
        if match:
            return json.loads(match.group())
    except (json.JSONDecodeError, AttributeError):
        pass
    return None


def _get_client() -> Groq:
    settings = get_settings()
    return Groq(api_key=settings.GROQ_API_KEY, timeout=25, max_retries=0)


def _get_claude_client():
    """Get async Anthropic client."""
    import anthropic
    settings = get_settings()
    if not settings.CLAUDE_API_KEY:
        raise RuntimeError("Groq rate-limited and CLAUDE_API_KEY not configured")
    return anthropic.AsyncAnthropic(api_key=settings.CLAUDE_API_KEY)


async def _claude_text(effort: str, **kwargs) -> str:
    """Call Claude and return the concatenated text blocks of the answer.

    The response may start with `thinking` blocks (adaptive thinking), so we
    never read content[0] blindly. Server-side fallback re-runs a declined
    request on another model; a final refusal raises ClaudeRefusalError.
    """
    settings = get_settings()
    client = _get_claude_client()
    response = await client.beta.messages.create(
        model=settings.CLAUDE_MODEL,
        max_tokens=CLAUDE_MAX_TOKENS,
        output_config={"effort": effort},
        betas=[_CLAUDE_FALLBACK_BETA],
        fallbacks="default",
        **kwargs,
    )
    if response.stop_reason == "refusal":
        category = getattr(response.stop_details, "category", None)
        raise ClaudeRefusalError(f"Claude declined the request (category={category})")
    text = "".join(b.text for b in response.content if b.type == "text").strip()
    if not text:
        raise RuntimeError(f"Claude returned no text (stop_reason={response.stop_reason})")
    return text


async def _claude_chat_fallback(
    messages: list[dict],
    system_prompt: str,
) -> str:
    """Chat via Claude (used when Groq fails)."""
    return await _claude_text("low", system=system_prompt, messages=messages)


ALLOWED_IMAGE_TYPES = {"image/jpeg", "image/png", "image/gif", "image/webp"}


def _normalize_content_type(content_type: str) -> str:
    """Normalize content type to one accepted by Claude Vision API."""
    if content_type in ALLOWED_IMAGE_TYPES:
        return content_type
    # Map common variants
    mapping = {
        "image/jpg": "image/jpeg",
        "image/heic": "image/jpeg",
        "image/heif": "image/jpeg",
        "image/bmp": "image/png",
        "image/tiff": "image/jpeg",
        "application/octet-stream": "image/jpeg",
    }
    return mapping.get(content_type, "image/jpeg")


async def _claude_vision_fallback(
    b64_image: str,
    content_type: str,
    prompt: str,
) -> str:
    """Image analysis via Claude Vision (used when Groq vision fails)."""
    content_type = _normalize_content_type(content_type)
    return await _claude_text(
        "medium",
        messages=[
            {
                "role": "user",
                "content": [
                    {
                        "type": "image",
                        "source": {
                            "type": "base64",
                            "media_type": content_type,
                            "data": b64_image,
                        },
                    },
                    {"type": "text", "text": prompt},
                ],
            }
        ],
    )


def _groq_failed(e: Exception, feature: str) -> float:
    """Log/alert a Groq failure and return the cooldown (seconds) before retrying Groq."""
    if _is_rate_limit(e):
        logger.warning(f"Groq {feature} rate-limited, switching to Claude for {GROQ_RATE_LIMIT_COOLDOWN}s")
        send_alert(error_type="groq_rate_limit", error_message=f"Groq {feature} лимит исчерпан, переключение на Claude", feature=feature)
        return GROQ_RATE_LIMIT_COOLDOWN
    logger.error(f"Groq {feature} failed, switching to Claude for {GROQ_ERROR_COOLDOWN}s: {e}")
    send_alert(error_type="groq_error", error_message=f"Groq {feature} ошибка, переключение на Claude: {e}", feature=feature)
    return GROQ_ERROR_COOLDOWN


async def _chat_via_claude(messages: list[dict], system_prompt: str) -> str:
    global last_provider
    try:
        reply = await _claude_chat_fallback(messages, system_prompt)
        last_provider = "claude"
        return reply
    except Exception as claude_err:
        logger.error(f"Claude chat failed: {claude_err}")
        send_alert(error_type="all_providers_down", error_message=f"Groq и Claude оба недоступны: {claude_err}", feature="chat")
        raise AllProvidersDownError("Все AI-провайдеры временно недоступны") from claude_err


async def get_chat_response(
    messages: list[dict],
    system_prompt: str,
) -> str:
    """Send messages to Groq, fall back to Claude on any Groq failure."""
    global _groq_chat_limited_until, last_provider
    settings = get_settings()

    # Groq failed recently — go straight to Claude
    if time.time() < _groq_chat_limited_until:
        logger.info("Groq chat in cooldown, using Claude")
        return await _chat_via_claude(messages, system_prompt)

    try:
        client = _get_client()
        full_messages = [{"role": "system", "content": system_prompt}] + messages
        response = await asyncio.to_thread(client.chat.completions.create,
            model=settings.GROQ_CHAT_MODEL,
            messages=full_messages,
            max_tokens=1024,
            temperature=0.7,
        )
        reply = response.choices[0].message.content
        if not reply or not reply.strip():
            raise RuntimeError("Groq chat returned an empty reply")
        last_provider = "groq"
        return reply
    except Exception as e:
        _groq_chat_limited_until = time.time() + _groq_failed(e, "chat")
        return await _chat_via_claude(messages, system_prompt)


def _photo_prompt(pet_species: str, complaint: str | None = None, language: str = "ru") -> str:
    """Build photo analysis prompt."""
    if language == "en":
        return _photo_prompt_en(pet_species, complaint)
    complaint_text = f"\nЖалоба владельца: {complaint}" if complaint else ""
    return f"""Ты — опытный ветеринарный врач. Проанализируй фото.{complaint_text}

ШАГ 1: Определи, есть ли на фото животное.
- Если на фото НЕТ животного (человек, предмет, еда, пейзаж и т.д.) — верни:
{{"condition": "не_животное", "confidence": 0.0, "severity": "низкая", "description": "На фото не обнаружено животное.", "recommendation": "Пожалуйста, загрузите фото вашего питомца.", "should_visit_vet": false}}

ШАГ 2: Проведи ДЕТАЛЬНЫЙ осмотр. Сначала перечисли ВСЁ что видишь на коже/шерсти/глазах/ушах перед тем как ставить оценку:
- Корочки, струпья, ранки, царапины, пятна, бугорки, папулы
- Покраснения, отёки, припухлости
- Участки без шерсти, проплешины
- Выделения из глаз, носа, ушей
- Тёмные точки (могут быть клещи, блохи, укусы насекомых)
- Изменения текстуры или цвета кожи
ВАЖНО: Даже МЕЛКИЕ корочки, тёмные точки или ранки — это НЕ норма. Владелец загрузил фото потому что его что-то беспокоит. Лучше перестраховаться.

Если после детального осмотра действительно НИЧЕГО подозрительного нет — condition="здоров".

ШАГ 3: Если обнаружена ЛЮБАЯ проблема — поставь КОНКРЕТНЫЙ предварительный диагноз как опытный ветеринарный врач ({pet_species}).

ДИАГНОСТИЧЕСКИЕ ПОДСКАЗКИ:
Кожа:
- Покраснение с мокнутием, эрозии → дерматит (аллергический, атопический, контактный)
- Пустулы и гной → пиодермия
- Округлая алопеция с шелушением → дерматофития (лишай)
- Локальная алопеция, покраснение, чешуйки → демодекоз
- Острое мокнущее воспаление → мокнущая экзема
- Множественные мелкие корочки, тёмные точки (особенно на голове/ушах) → укусы клещей (возможен пироплазмоз, боррелиоз/болезнь Лайма, эрлихиоз)
- Расчёсы, мелкие тёмные точки в шерсти → блошиный дерматит
- Рана/травма — ТОЛЬКО при явных порезах/разрывах ткани

Глаза: конъюнктивит, блефарит, кератит, увеит
Уши: отит (наружный/средний), отодектоз (ушной клещ), гематома ушной раковины
Нос: ринит, гиперкератоз
Ротовая полость: стоматит, гингивит, зубной камень

ВАЖНО: Ставь КОНКРЕТНЫЙ диагноз, а НЕ "подозрение на кожные повреждения" или "наблюдаются корочки". Владелец ждёт от тебя предварительное медицинское заключение.

ЯЗЫК: Весь ответ СТРОГО на русском языке. Никаких английских терминов.

Ответь СТРОГО в формате JSON:
{{"condition": "конкретный диагноз на русском", "confidence": 0.0-1.0, "severity": "низкая|средняя|высокая", "description": "что видно на фото + обоснование диагноза", "recommendation": "конкретные рекомендации по лечению и обследованию", "should_visit_vet": true|false}}"""


def _photo_prompt_en(pet_species: str, complaint: str | None = None) -> str:
    """Build English photo analysis prompt."""
    complaint_text = f"\nOwner's complaint: {complaint}" if complaint else ""
    return f"""CRITICAL LANGUAGE REQUIREMENT: You MUST respond ENTIRELY in English. Every single word must be in English. Do NOT use Russian, Chinese, or any other language. This is mandatory.

You are an experienced veterinarian. Analyze the photo.{complaint_text}

STEP 1: Determine if there is an animal in the photo.
- If there is NO animal (person, object, food, landscape, etc.) — return:
{{"condition": "not_animal", "confidence": 0.0, "severity": "low", "description": "No animal was found in the photo.", "recommendation": "Please upload a photo of your pet.", "should_visit_vet": false}}

STEP 2: Perform a DETAILED examination. First list EVERYTHING you see on the skin/fur/eyes/ears before making an assessment:
- Crusts, scabs, wounds, scratches, spots, bumps, papules
- Redness, swelling, puffiness
- Hairless areas, bald patches
- Discharge from eyes, nose, ears
- Dark spots (may be ticks, fleas, insect bites)
- Changes in skin texture or color
IMPORTANT: Even SMALL crusts, dark spots, or wounds are NOT normal. The owner uploaded the photo because something is bothering them. Better to err on the side of caution.

If after detailed examination there is truly NOTHING suspicious — condition="healthy".

STEP 3: If ANY problem is found — provide a SPECIFIC preliminary diagnosis as an experienced veterinarian ({pet_species}).

DIAGNOSTIC HINTS:
Skin:
- Redness with weeping, erosions → dermatitis (allergic, atopic, contact)
- Pustules and pus → pyoderma
- Circular alopecia with scaling → dermatophytosis (ringworm)
- Localized alopecia, redness, flakes → demodicosis
- Acute weeping inflammation → wet eczema
- Multiple small crusts, dark spots (especially on head/ears) → tick bites (possible babesiosis, Lyme disease, ehrlichiosis)
- Scratching marks, small dark dots in fur → flea allergy dermatitis
- Wound/trauma — ONLY with obvious cuts/tissue tears

Eyes: conjunctivitis, blepharitis, keratitis, uveitis
Ears: otitis (external/middle), ear mites (otodectes), ear hematoma
Nose: rhinitis, hyperkeratosis
Oral cavity: stomatitis, gingivitis, dental calculus

IMPORTANT: Give a SPECIFIC diagnosis, NOT "suspected skin damage" or "crusts observed". The owner expects a preliminary medical assessment from you.

LANGUAGE: The entire response MUST be in English only.

Respond STRICTLY in JSON format:
{{"condition": "specific diagnosis in English", "confidence": 0.0-1.0, "severity": "low|medium|high", "description": "what is visible in the photo + diagnosis rationale", "recommendation": "specific treatment and examination recommendations", "should_visit_vet": true|false}}"""


def _has_cyrillic(text: str) -> bool:
    """Check if text contains Cyrillic characters."""
    return bool(re.search(r'[а-яА-ЯёЁ]', text))


def _has_latin(text: str) -> bool:
    """Check if text contains Latin letters."""
    return bool(re.search(r'[a-zA-Z]', text))


# Known EN→RU term mappings for post-processing LLM output
_EN_TO_RU_TERMS = {
    "keratitis": "кератит",
    "keatitis": "кератит",  # common LLM typo (missing 'r')
    "keratoconjunctivitis": "кератоконъюнктивит",
    "bilateral keratoconjunctivitis": "двусторонний кератоконъюнктивит",
    "conjunctivitis": "конъюнктивит",
    "blepharitis": "блефарит",
    "dermatitis": "дерматит",
    "dermatophytosis": "дерматофития",
    "ringworm": "дерматофития (лишай)",
    "pyoderma": "пиодермия",
    "demodicosis": "демодекоз",
    "otitis": "отит",
    "rhinitis": "ринит",
    "stomatitis": "стоматит",
    "gingivitis": "гингивит",
    "uveitis": "увеит",
    "hot spot": "мокнущая экзема",
    "not_animal": "не_животное",
    "healthy": "здоров",
}

# Cyrillic letters that look identical to Latin (confusables).
# Used for two cases:
#   1. Fix latin embedded in cyrillic word: 'кoнъюнктивит' → 'конъюнктивит'
#   2. Transliterate cyr→lat for dictionary lookup: 'кеatitis' → 'keatitis'
_LAT_TO_CYR_CONFUSABLES = {
    # lowercase
    'a':'а', 'b':'в', 'c':'с', 'e':'е', 'h':'н', 'k':'к', 'm':'м',
    'o':'о', 'p':'р', 't':'т', 'x':'х', 'y':'у',
    # uppercase
    'A':'А', 'B':'В', 'C':'С', 'E':'Е', 'H':'Н', 'K':'К', 'M':'М',
    'O':'О', 'P':'Р', 'T':'Т', 'X':'Х', 'Y':'У',
}
_CYR_TO_LAT_CONFUSABLES = {v: k for k, v in _LAT_TO_CYR_CONFUSABLES.items()}


def _count_scripts(text: str) -> tuple[int, int]:
    """Return (cyrillic_letters_count, latin_letters_count)."""
    cyr = len(re.findall(r'[а-яА-ЯёЁ]', text))
    lat = len(re.findall(r'[a-zA-Z]', text))
    return cyr, lat


def _fix_confusables(text: str, target_script: str) -> str:
    """Replace confusable letters to make word consistent in one script."""
    if target_script == "cyr":
        return ''.join(_LAT_TO_CYR_CONFUSABLES.get(c, c) for c in text)
    else:  # lat
        return ''.join(_CYR_TO_LAT_CONFUSABLES.get(c, c) for c in text)


def _normalize_mixed_script(text: str, target_lang: str) -> str:
    """Detect and fix mixed Cyrillic/Latin condition labels.

    Real LLM broken outputs from prod:
    - 'кеatitis'   (к-cyr + еatitis-lat, typo for keratitis without 'r')
    - 'кoнъюнктивит' (o is latin inside cyrillic word)

    Strategy (applied in order):
    1. Pure script? return as-is.
    2. target=ru and mostly-cyrillic (≥60% cyr letters) — fix confusables latin→cyr.
    3. target=en and mostly-latin — fix confusables cyr→lat.
    4. Still mixed → try dictionary lookup (transliterate cyr→lat or lat→cyr, substring match).
    5. Give up — strip minority script.
    """
    if not text:
        return text
    cyr, lat = _count_scripts(text)
    if cyr == 0 or lat == 0:
        return text  # pure script — nothing to fix

    original = text
    total = cyr + lat

    # Step 2/3: fix confusables if one script dominates
    if target_lang == "ru" and cyr / total >= 0.5:
        # Fix latin confusables embedded in cyrillic word (e.g. 'кoнъюнктивит')
        # Only replace latin letters surrounded by cyrillic to avoid breaking 'not_animal'
        def _replace_confusable(m):
            c = m.group(0)
            return _LAT_TO_CYR_CONFUSABLES.get(c, c)
        fixed = re.sub(r'(?<=[а-яА-ЯёЁ])[a-zA-Z](?=[а-яА-ЯёЁ])|(?<=[а-яА-ЯёЁ])[a-zA-Z](?=[a-zA-Z][а-яА-ЯёЁ])', _replace_confusable, text)
        if fixed != text:
            logger.info(f"Fixed latin confusables in cyrillic word: '{text}' → '{fixed}'")
            text = fixed
            cyr, lat = _count_scripts(text)
            if lat == 0:
                return text
    elif target_lang == "en" and lat / total >= 0.5:
        fixed = re.sub(r'(?<=[a-zA-Z])[а-яА-ЯёЁ](?=[a-zA-Z])', lambda m: _CYR_TO_LAT_CONFUSABLES.get(m.group(0), m.group(0)), text)
        if fixed != text:
            logger.info(f"Fixed cyrillic confusables in latin word: '{text}' → '{fixed}'")
            text = fixed
            cyr, lat = _count_scripts(text)
            if cyr == 0:
                return text

    # Step 4: transliterate cyr letters that look like latin, and try dictionary lookup
    lower = text.lower()
    translit_to_lat = ''.join(_CYR_TO_LAT_CONFUSABLES.get(c, c).lower() for c in lower)
    # Keep only letters for substring comparison
    translit_stripped = re.sub(r'[^a-z]', '', translit_to_lat)
    for en, ru in _EN_TO_RU_TERMS.items():
        en_stripped = re.sub(r'[^a-z]', '', en.lower())
        if en_stripped and en_stripped in translit_stripped:
            result = ru if target_lang == "ru" else en
            logger.info(f"Normalized mixed-script '{original}' → '{result}' via dictionary")
            return result

    # Step 5: strip the minority script
    if target_lang == "ru":
        only_cyr = re.sub(r'[a-zA-Z]', '', text).strip(' -_.,')
        if len(only_cyr) >= 3:
            logger.warning(f"Stripped latin from mixed-script '{original}' → '{only_cyr}'")
            return only_cyr
    else:
        only_lat = re.sub(r'[а-яА-ЯёЁ]', '', text).strip(' -_.,')
        if len(only_lat) >= 3:
            logger.warning(f"Stripped cyrillic from mixed-script '{original}' → '{only_lat}'")
            return only_lat
    return text


async def _translate_result_to_en(result: dict) -> dict:
    """Translate Russian vision result fields to English using Claude."""
    try:
        settings = get_settings()
        if not settings.CLAUDE_API_KEY:
            return result
        prompt = f"""Translate this veterinary diagnosis JSON from Russian to English. Keep the JSON structure exactly the same, only translate the text values. Return ONLY valid JSON, no markdown.

{json.dumps(result, ensure_ascii=False)}"""
        translated_text = await _claude_text("low", messages=[{"role": "user", "content": prompt}])
        logger.info(f"Claude translation: {translated_text[:100]}")
        translated = _parse_json_response(translated_text)
        if translated:
            return translated
        logger.warning("Could not parse translated JSON")
    except Exception as e:
        logger.warning(f"Translation fallback failed: {e}")
    return result


async def _parse_vision_result(raw_text: str, language: str = "ru") -> dict:
    """Parse vision model response into structured dict."""
    parsed = _parse_json_response(raw_text)
    if parsed:
        # If EN requested but response is in Russian, translate
        if language == "en" and _has_cyrillic(parsed.get("condition", "") + parsed.get("description", "")):
            logger.info("EN requested but got Russian response, translating via Claude")
            return await _translate_result_to_en(parsed)
        # Fix mixed-script labels (e.g. "кеatitis" — к-cyr + latin)
        if "condition" in parsed and isinstance(parsed["condition"], str):
            parsed["condition"] = _normalize_mixed_script(parsed["condition"], language)
        return parsed
    if language == "en":
        return {
            "condition": "Could not determine",
            "confidence": 0.0,
            "severity": "medium",
            "description": raw_text,
            "recommendation": "We recommend showing your pet to a veterinarian for an accurate diagnosis.",
            "should_visit_vet": True,
        }
    return {
        "condition": "Не удалось определить",
        "confidence": 0.0,
        "severity": "средняя",
        "description": raw_text,
        "recommendation": "Рекомендуем показать питомца ветеринару для точной диагностики.",
        "should_visit_vet": True,
    }


MAX_IMAGE_BYTES = 4 * 1024 * 1024  # 4MB (Claude limit is 5MB, leave margin)


def _compress_image(image_bytes: bytes, content_type: str, max_bytes: int = MAX_IMAGE_BYTES) -> tuple[bytes, str]:
    """Compress image if it exceeds max_bytes. Returns (bytes, content_type)."""
    if len(image_bytes) <= max_bytes:
        return image_bytes, content_type
    try:
        from PIL import Image
        import io
        img = Image.open(io.BytesIO(image_bytes))
        # Convert RGBA/palette to RGB for JPEG
        if img.mode in ("RGBA", "P", "LA"):
            img = img.convert("RGB")
        # Resize if very large
        max_dim = 2048
        if max(img.size) > max_dim:
            img.thumbnail((max_dim, max_dim), Image.LANCZOS)
        # Compress as JPEG with decreasing quality
        for quality in (85, 70, 50, 30):
            buf = io.BytesIO()
            img.save(buf, format="JPEG", quality=quality)
            if buf.tell() <= max_bytes:
                logger.info(f"Compressed image: {len(image_bytes)} -> {buf.tell()} bytes (q={quality})")
                return buf.getvalue(), "image/jpeg"
        # Last resort: force small
        buf = io.BytesIO()
        img.thumbnail((1024, 1024), Image.LANCZOS)
        img.save(buf, format="JPEG", quality=30)
        logger.info(f"Force-compressed image: {len(image_bytes)} -> {buf.tell()} bytes")
        return buf.getvalue(), "image/jpeg"
    except Exception as e:
        logger.warning(f"Image compression failed: {e}, using original")
        return image_bytes, content_type


async def _groq_vision(
    b64_image: str,
    content_type: str,
    prompt: str,
    max_tokens: int,
    feature: str,
) -> str:
    """Run a vision prompt on Groq; raise on failure.

    Transient errors are retried (3 attempts); non-retryable ones (404 removed
    model, 400, 413…) and rate limits fail fast and put Groq vision into
    cooldown, during which this raises immediately.
    """
    global _groq_vision_limited_until
    if time.time() < _groq_vision_limited_until:
        raise RuntimeError("Groq vision in cooldown after a recent failure")

    settings = get_settings()
    data_uri = f"data:{content_type};base64,{b64_image}"
    last_error: Exception | None = None
    for attempt in range(3):
        try:
            client = _get_client()
            response = await asyncio.to_thread(client.chat.completions.create,
                model=settings.GROQ_VISION_MODEL,
                messages=[
                    {
                        "role": "user",
                        "content": [
                            {"type": "image_url", "image_url": {"url": data_uri}},
                            {"type": "text", "text": prompt},
                        ],
                    }
                ],
                max_tokens=max_tokens,
            )
            raw_text = response.choices[0].message.content
            if raw_text and raw_text.strip():
                return raw_text
            last_error = RuntimeError("Groq vision returned an empty reply")
        except Exception as e:
            last_error = e
            if _is_rate_limit(e) or getattr(e, "status_code", None) in _NON_RETRYABLE_STATUS:
                break
        logger.warning(f"Groq vision ({feature}) attempt {attempt+1}/3 failed: {last_error}")
        if attempt < 2:
            await asyncio.sleep(2)
    _groq_vision_limited_until = time.time() + _groq_failed(last_error, feature)
    raise last_error


async def _vision_with_fallback(
    b64_image: str,
    content_type: str,
    prompt: str,
    max_tokens: int,
    feature: str,
) -> str:
    """Run a vision prompt on the primary provider (settings.VISION_PRIMARY),
    falling back to the other one on any failure."""
    global last_provider

    async def claude() -> str:
        try:
            return await _claude_vision_fallback(b64_image, content_type, prompt)
        except Exception as e:
            logger.error(f"Claude vision ({feature}) failed: {e}")
            send_alert(error_type="claude_error", error_message=f"Claude vision ошибка ({feature}): {e}", feature=feature)
            raise

    async def groq() -> str:
        return await _groq_vision(b64_image, content_type, prompt, max_tokens, feature)

    providers = [("claude", claude), ("groq", groq)]
    if get_settings().VISION_PRIMARY == "groq":
        providers.reverse()

    errors = []
    for name, call in providers:
        try:
            raw_text = await call()
            last_provider = name
            return raw_text
        except Exception as e:
            errors.append(f"{name}: {e}")
    send_alert(error_type="all_providers_down", error_message=f"Groq и Claude vision оба недоступны ({feature}): {'; '.join(errors)}", feature=feature)
    raise AllProvidersDownError("Все AI-провайдеры временно недоступны")


async def analyze_photo(
    image_bytes: bytes,
    pet_species: str,
    content_type: str = "image/jpeg",
    complaint: str | None = None,
    language: str = "ru",
) -> dict:
    """Analyze pet photo: Groq vision → Claude vision fallback."""
    # Compress large images
    image_bytes, content_type = _compress_image(image_bytes, content_type)
    b64_image = base64.b64encode(image_bytes).decode("utf-8")
    prompt = _photo_prompt(pet_species, complaint, language=language)
    logger.info(f"Photo prompt language={language!r}, prompt starts with: {prompt[:80]!r}")

    raw_text = await _vision_with_fallback(b64_image, content_type, prompt, max_tokens=1024, feature="photo")
    return await _parse_vision_result(raw_text, language=language)


async def interpret_lab_results_image(
    image_bytes: bytes,
    pet_species: str,
    content_type: str = "image/jpeg",
    language: str = "ru",
) -> dict:
    """Read lab results from image: Groq vision → Claude vision fallback."""
    # Compress large images — phone photos of lab printouts often exceed
    # Claude's 5MB request limit (413 request_too_large).
    image_bytes, content_type = _compress_image(image_bytes, content_type)
    b64_image = base64.b64encode(image_bytes).decode("utf-8")

    if language == "en":
        prompt = f"""CRITICAL LANGUAGE REQUIREMENT: You MUST respond ENTIRELY in English. Every single word must be in English. Do NOT use Russian or any other language.

You are an experienced veterinarian. The photo shows lab results for a {pet_species}.

STEP 1: Read ALL values from the photo (parameter names and their numerical values).
STEP 2: Determine which parameters are outside the normal range for a {pet_species}.
STEP 3: Based on the combination of anomalies, suggest a possible diagnosis or condition.
STEP 4: Provide a detailed conclusion in English. At the end, ALWAYS add: "These results are preliminary. For an accurate diagnosis and treatment plan, please consult a veterinarian."

Respond STRICTLY in English. Respond in JSON format:
{{"extracted_text": "recognized text", "parsed_values": {{"parameter": "value (normal: X-Y)", ...}}, "anomalies": ["anomaly 1", ...], "diagnosis": "suspected diagnosis", "summary": "detailed conclusion with recommendation to consult a veterinarian"}}"""
        fallback = {"extracted_text": "", "parsed_values": {}, "anomalies": [], "summary": "Could not recognize lab results. Please try uploading a clearer photo."}
    else:
        prompt = f"""Ты — опытный ветеринарный врач. На фото результаты анализов {pet_species}.

ШАГ 1: Прочитай ВСЕ значения с фото (названия показателей и их числовые значения).
ШАГ 2: Определи, какие показатели выходят за пределы нормы для {pet_species}.
ШАГ 3: На основе совокупности отклонений предположи возможный диагноз или состояние.
ШАГ 4: Дай развёрнутое заключение на русском языке. В конце ОБЯЗАТЕЛЬНО добавь: "Данные результаты носят предварительный характер. Для точного диагноза и назначения лечения обратитесь к ветеринарному врачу."

Отвечай СТРОГО на русском. Ответь в формате JSON:
{{"extracted_text": "распознанный текст", "parsed_values": {{"показатель": "значение (норма: X-Y)", ...}}, "anomalies": ["отклонение 1", ...], "diagnosis": "предполагаемый диагноз", "summary": "развёрнутое заключение с рекомендацией обратиться к ветеринару"}}"""
        fallback = {"extracted_text": "", "parsed_values": {}, "anomalies": [], "summary": "Не удалось распознать анализы. Попробуйте загрузить более чёткое фото."}

    raw_text = await _vision_with_fallback(b64_image, content_type, prompt, max_tokens=2048, feature="lab")
    parsed = _parse_json_response(raw_text)
    if parsed:
        return parsed

    return {"extracted_text": raw_text, "parsed_values": {}, "anomalies": [], "summary": raw_text}
