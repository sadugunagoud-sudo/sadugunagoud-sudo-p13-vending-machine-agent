"""Multi-Provider AI Model API Client for P13 Vending Machine FSM Agent.

Supports instructor-provided or local AI model APIs using Python stdlib only:
  - gemini: Google Gemini API (GEMINI_API_KEY / GOOGLE_API_KEY)
  - openai: OpenAI or any OpenAI-compatible endpoint (OPENAI_API_KEY, OPENAI_BASE_URL)
  - anthropic: Anthropic Messages API (ANTHROPIC_API_KEY)
  - ollama: Local Ollama server (http://localhost:11434)
  - fault_injection_test: Deterministic offline test harness for validating the
    repair loop without network access (clearly flagged as synthetic test mode).
"""

from __future__ import annotations

import copy
import json
import os
import re
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any, Dict, List, Optional

from .hand_designs import build_hand_state_table
from .models import ErrorCategory, StateTable, Transition, VendingTask


@dataclass
class LLMResponse:
    """Response wrapper with exact model metadata for logging and AI-use declaration."""

    raw_text: str
    parsed_json: Optional[Dict[str, Any]]
    provider: str
    model_name: str
    model_version: str
    latency_ms: float
    is_synthetic_test: bool = False


def extract_json_object(text: str) -> Optional[Dict[str, Any]]:
    """Extract a JSON object from raw LLM text, handling markdown code fences."""
    text = text.strip()
    fence_match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, flags=re.DOTALL | re.IGNORECASE)
    if fence_match:
        candidate = fence_match.group(1)
        try:
            obj = json.loads(candidate)
            if isinstance(obj, dict):
                return obj
        except json.JSONDecodeError:
            pass

    start = text.find("{")
    end = text.rfind("}")
    if start != -1 and end != -1 and end > start:
        try:
            obj = json.loads(text[start : end + 1])
            if isinstance(obj, dict):
                return obj
        except json.JSONDecodeError:
            pass
    return None


class BaseAIProvider:
    """Abstract interface for AI Model API backends."""

    provider_name: str = "base"
    model_name: str = "unknown"
    model_version: str = "unknown"
    is_synthetic_test: bool = False

    def generate(
        self,
        system_prompt: str,
        messages: List[Dict[str, str]],
        task: Optional[VendingTask] = None,
        attempt_idx: int = 0,
    ) -> LLMResponse:
        raise NotImplementedError


def _sanitize_url(url: str) -> str:
    return re.sub(r"([?&]key=)[^&]+", r"\1***", url)


def _http_post_json(
    url: str,
    payload: Dict[str, Any],
    headers: Dict[str, str],
    timeout: int = 90,
    max_retries: int = 4,
) -> Dict[str, Any]:
    data = json.dumps(payload).encode("utf-8")
    safe_url = _sanitize_url(url)
    for attempt in range(max_retries + 1):
        req = urllib.request.Request(url, data=data, headers=headers, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                body = resp.read().decode("utf-8")
                return json.loads(body)
        except urllib.error.HTTPError as exc:
            err_body = exc.read().decode("utf-8", errors="replace")
            if exc.code in (429, 500, 502, 503, 504) and attempt < max_retries:
                retry_after = exc.headers.get("Retry-After") if exc.headers else None
                wait_s = float(retry_after) if (retry_after and retry_after.isdigit()) else min(45.0, 6.0 * (2**attempt))
                print(f"  [API rate/transient HTTP {exc.code}] Waiting {wait_s:.0f}s before retry ({attempt + 1}/{max_retries})...", flush=True)
                time.sleep(wait_s)
                continue
            raise RuntimeError(f"HTTP {exc.code} from {safe_url}: {err_body}") from exc
        except urllib.error.URLError as exc:
            if attempt < max_retries:
                wait_s = 4.0 * (attempt + 1)
                time.sleep(wait_s)
                continue
            raise RuntimeError(f"Network error contacting {safe_url}: {exc.reason}") from exc
    raise RuntimeError(f"Exhausted retries contacting {safe_url}")


def _http_get_json(url: str, headers: Dict[str, str], timeout: int = 30) -> Dict[str, Any]:
    safe_url = _sanitize_url(url)
    req = urllib.request.Request(url, headers=headers, method="GET")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        err_body = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"HTTP {exc.code} from {safe_url}: {err_body}") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"Network error contacting {safe_url}: {exc.reason}") from exc


class GeminiProvider(BaseAIProvider):
    """Google Gemini REST API backend (supports both AI Studio and Vertex AI Express keys)."""

    provider_name = "gemini"

    _PREFERRED_FLASH_MODELS = (
        "gemini-3.8-flash",
        "gemini-3.6-flash",
        "gemini-3-flash-preview",
        "gemini-3-flash",
        "gemini-2.5-flash",
        "gemini-2.5-flash-lite",
        "gemini-2.0-flash",
    )

    def __init__(self, model_name: str = "gemini-2.5-flash", api_key: Optional[str] = None, temperature: float = 0.2):
        raw_key = api_key or os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
        if not raw_key or not raw_key.strip():
            raise ValueError("Missing GEMINI_API_KEY or GOOGLE_API_KEY environment variable.")
        self.api_key = raw_key.strip()
        self.model_name = model_name.strip()
        self.model_version = self.model_name
        self.temperature = temperature
        self._resolved_url: Optional[str] = None

    def _headers(self) -> Dict[str, str]:
        return {
            "Content-Type": "application/json",
            "x-goog-api-key": self.api_key,
        }

    def _discover_ai_studio_models(self) -> List[str]:
        try:
            data = _http_get_json("https://generativelanguage.googleapis.com/v1beta/models", self._headers())
        except RuntimeError:
            return []
        available: List[str] = []
        skip_tokens = ("tts", "image", "audio", "robotics", "embedding", "aqa", "lyria", "veo", "imagen", "computer-use")
        for m in data.get("models", []):
            methods = m.get("supportedGenerationMethods", [])
            if "generateContent" not in methods:
                continue
            name = str(m.get("name", ""))
            if name.startswith("models/"):
                name = name[len("models/") :]
            low = name.lower()
            if not name or any(tok in low for tok in skip_tokens):
                continue
            if name:
                available.append(name)
        if not available:
            return []
        # Rank preferred Flash models first, then any other Flash models, then remaining models
        ordered: List[str] = []
        for pref in self._PREFERRED_FLASH_MODELS:
            if pref in available and pref not in ordered:
                ordered.append(pref)
        for m in available:
            if "flash" in m.lower() and m not in ordered:
                ordered.append(m)
        for m in available:
            if m not in ordered:
                ordered.append(m)
        return ordered

    def _post_with_fallback(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        headers = self._headers()
        if self._resolved_url is not None:
            try:
                return _http_post_json(self._resolved_url, payload, headers, max_retries=5)
            except RuntimeError as exc:
                if "HTTP 503" not in str(exc) and "HTTP 429" not in str(exc):
                    raise
                print(f"  [Gemini] '{self.model_name}' congested; switching to an available fallback model...", flush=True)
                self._resolved_url = None

        # Build candidate (url, model_id, label) sequence:
        # 1. Requested model on Google AI Studio
        # 2. Discovered AI Studio models (handles 404/503/429)
        # 3. Vertex AI Express Mode endpoints (for AQ. Express keys)
        candidates: List[tuple[str, str, str]] = [
            (
                f"https://generativelanguage.googleapis.com/v1beta/models/{self.model_name}:generateContent",
                self.model_name,
                "Google AI Studio",
            )
        ]

        last_err: Optional[Exception] = None
        tried_urls = set()

        def try_candidate(url: str, mod: str, label: str) -> Optional[Dict[str, Any]]:
            nonlocal last_err
            if url in tried_urls:
                return None
            tried_urls.add(url)
            try:
                resp = _http_post_json(url, payload, headers, max_retries=1)
                self._resolved_url = url
                if mod != self.model_name:
                    print(f"  [Gemini] Auto-selected '{mod}' via {label}", flush=True)
                    self.model_name = mod
                    self.model_version = mod
                elif label != "Google AI Studio":
                    print(f"  [Gemini] Connected via {label} using '{mod}'", flush=True)
                return resp
            except RuntimeError as exc:
                last_err = exc
                msg = str(exc)
                # Continue fallback on missing model/endpoint OR overloaded/rate-limited model
                if any(code in msg for code in ("HTTP 404", "HTTP 400", "HTTP 403", "HTTP 503", "HTTP 429")):
                    print(f"  [Gemini] Skipping '{mod}' on {label} ({msg.splitlines()[0][:80]})", flush=True)
                    return None
                raise

        for url, mod, label in candidates:
            res = try_candidate(url, mod, label)
            if res is not None:
                return res

        # Probe AI Studio /v1beta/models dynamically
        for mod in self._discover_ai_studio_models()[:12]:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{mod}:generateContent"
            res = try_candidate(url, mod, "Google AI Studio")
            if res is not None:
                return res

        # Probe Vertex AI Express Mode endpoints (handles Vertex Express AQ. keys)
        express_models = [self.model_name] + [m for m in self._PREFERRED_FLASH_MODELS if m != self.model_name]
        for api_ver in ("v1beta1", "v1"):
            for mod in express_models:
                url = f"https://aiplatform.googleapis.com/{api_ver}/publishers/google/models/{mod}:generateContent"
                res = try_candidate(url, mod, f"Vertex AI Express ({api_ver})")
                if res is not None:
                    return res

        if last_err is not None:
            raise last_err
        raise RuntimeError("No working Gemini API endpoint/model found for the supplied API key.")

    def generate(
        self,
        system_prompt: str,
        messages: List[Dict[str, str]],
        task: Optional[VendingTask] = None,
        attempt_idx: int = 0,
    ) -> LLMResponse:
        t0 = time.perf_counter()
        contents = []
        for msg in messages:
            role = "model" if msg["role"] == "assistant" else "user"
            contents.append({"role": role, "parts": [{"text": msg["content"]}]})

        payload = {
            "systemInstruction": {"parts": [{"text": system_prompt}]},
            "contents": contents,
            "generationConfig": {
                "temperature": self.temperature,
                "responseMimeType": "application/json",
            },
        }
        resp_data = self._post_with_fallback(payload)
        latency = (time.perf_counter() - t0) * 1000.0

        text = ""
        candidates = resp_data.get("candidates", [])
        if candidates:
            parts = candidates[0].get("content", {}).get("parts", [])
            text = "".join(p.get("text", "") for p in parts)
        version = resp_data.get("modelVersion", self.model_name)
        return LLMResponse(
            raw_text=text,
            parsed_json=extract_json_object(text),
            provider=self.provider_name,
            model_name=self.model_name,
            model_version=str(version),
            latency_ms=latency,
            is_synthetic_test=False,
        )


class OpenAICompatibleProvider(BaseAIProvider):
    """OpenAI / OpenAI-compatible Chat Completions backend."""

    provider_name = "openai"

    def __init__(
        self,
        model_name: str = "gpt-4o-mini",
        api_key: Optional[str] = None,
        base_url: Optional[str] = None,
        temperature: float = 0.2,
    ):
        self.api_key = api_key or os.environ.get("OPENAI_API_KEY")
        if not self.api_key:
            raise ValueError("Missing OPENAI_API_KEY environment variable.")
        self.base_url = (base_url or os.environ.get("OPENAI_BASE_URL") or "https://api.openai.com/v1").rstrip("/")
        self.model_name = model_name
        self.model_version = model_name
        self.temperature = temperature

    def generate(
        self,
        system_prompt: str,
        messages: List[Dict[str, str]],
        task: Optional[VendingTask] = None,
        attempt_idx: int = 0,
    ) -> LLMResponse:
        t0 = time.perf_counter()
        url = f"{self.base_url}/chat/completions"
        chat_msgs = [{"role": "system", "content": system_prompt}] + messages
        payload = {
            "model": self.model_name,
            "messages": chat_msgs,
            "temperature": self.temperature,
        }
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self.api_key}",
        }
        resp_data = _http_post_json(url, payload, headers)
        latency = (time.perf_counter() - t0) * 1000.0
        text = resp_data["choices"][0]["message"]["content"]
        model_ver = resp_data.get("model", self.model_name)
        return LLMResponse(
            raw_text=text,
            parsed_json=extract_json_object(text),
            provider=self.provider_name,
            model_name=self.model_name,
            model_version=str(model_ver),
            latency_ms=latency,
            is_synthetic_test=False,
        )


class AnthropicProvider(BaseAIProvider):
    """Anthropic Claude Messages API backend."""

    provider_name = "anthropic"

    def __init__(self, model_name: str = "claude-3-5-sonnet-latest", api_key: Optional[str] = None, temperature: float = 0.2):
        self.api_key = api_key or os.environ.get("ANTHROPIC_API_KEY")
        if not self.api_key:
            raise ValueError("Missing ANTHROPIC_API_KEY environment variable.")
        self.model_name = model_name
        self.model_version = model_name
        self.temperature = temperature

    def generate(
        self,
        system_prompt: str,
        messages: List[Dict[str, str]],
        task: Optional[VendingTask] = None,
        attempt_idx: int = 0,
    ) -> LLMResponse:
        t0 = time.perf_counter()
        url = "https://api.anthropic.com/v1/messages"
        payload = {
            "model": self.model_name,
            "max_tokens": 2048,
            "temperature": self.temperature,
            "system": system_prompt,
            "messages": messages,
        }
        headers = {
            "Content-Type": "application/json",
            "x-api-key": self.api_key,
            "anthropic-version": "2023-06-01",
        }
        resp_data = _http_post_json(url, payload, headers)
        latency = (time.perf_counter() - t0) * 1000.0
        blocks = resp_data.get("content", [])
        text = "".join(b.get("text", "") for b in blocks if b.get("type") == "text")
        model_ver = resp_data.get("model", self.model_name)
        return LLMResponse(
            raw_text=text,
            parsed_json=extract_json_object(text),
            provider=self.provider_name,
            model_name=self.model_name,
            model_version=str(model_ver),
            latency_ms=latency,
            is_synthetic_test=False,
        )


class OllamaProvider(BaseAIProvider):
    """Local Ollama server backend."""

    provider_name = "ollama"

    def __init__(self, model_name: str = "llama3.1", base_url: str = "http://localhost:11434", temperature: float = 0.2):
        self.base_url = base_url.rstrip("/")
        self.model_name = model_name
        self.model_version = model_name
        self.temperature = temperature

    def generate(
        self,
        system_prompt: str,
        messages: List[Dict[str, str]],
        task: Optional[VendingTask] = None,
        attempt_idx: int = 0,
    ) -> LLMResponse:
        t0 = time.perf_counter()
        url = f"{self.base_url}/api/chat"
        chat_msgs = [{"role": "system", "content": system_prompt}] + messages
        payload = {
            "model": self.model_name,
            "messages": chat_msgs,
            "stream": False,
            "format": "json",
            "options": {"temperature": self.temperature},
        }
        resp_data = _http_post_json(url, payload, {"Content-Type": "application/json"})
        latency = (time.perf_counter() - t0) * 1000.0
        text = resp_data.get("message", {}).get("content", "")
        return LLMResponse(
            raw_text=text,
            parsed_json=extract_json_object(text),
            provider=self.provider_name,
            model_name=self.model_name,
            model_version=self.model_name,
            latency_ms=latency,
            is_synthetic_test=False,
        )


def inject_fault_into_table(table: StateTable, fault_type: ErrorCategory) -> StateTable:
    """Create a deterministically seeded faulty StateTable for repair-loop validation.

    Covers all 5 common FSM errors listed on PDF Page 14.
    """
    faulty = copy.deepcopy(table)
    max_coin = max(faulty.coins)
    min_nonzero_coin = min(c for c in faulty.coins if c > 0)
    non_reset_states = [s for s in faulty.states if s != faulty.reset_state]
    last_state = non_reset_states[-1] if non_reset_states else faulty.reset_state

    if fault_type == ErrorCategory.MISSING_TRANSITIONS:
        # Remove the transition for max_coin on the highest non-reset state
        faulty.transitions[last_state].pop(max_coin, None)

    elif fault_type == ErrorCategory.WRONG_TOTAL_RELEASE:
        # Release prematurely on min_nonzero_coin from reset_state (before reaching price)
        if min_nonzero_coin < faulty.price:
            faulty.transitions[faulty.reset_state][min_nonzero_coin] = Transition(
                next_state=faulty.reset_state,
                release=1,
                change=0,
            )

    elif fault_type == ErrorCategory.NOT_RESET_AFTER_RELEASE:
        # Release properly on a vend transition, but transition to a non-reset state instead of S0
        fixed = False
        for st in reversed(faulty.states):
            for c in sorted(faulty.coins, reverse=True):
                tr = faulty.transitions[st][c]
                if tr.release == 1 and non_reset_states:
                    faulty.transitions[st][c] = Transition(
                        next_state=non_reset_states[0],
                        release=1,
                        change=tr.change,
                    )
                    fixed = True
                    break
            if fixed:
                break

    elif fault_type == ErrorCategory.OVERPAYMENT_MISHANDLED:
        # Find an overpayment transition (balance + coin > price) and corrupt its release/change
        overpay_found = False
        for st in faulty.states:
            bal = faulty.state_balances.get(st, int(st[1:]) if st.startswith("S") and st[1:].isdigit() else 0)
            for c in faulty.coins:
                if bal + c > faulty.price:
                    tr = faulty.transitions[st][c]
                    if faulty.has_change_return:
                        faulty.transitions[st][c] = Transition(next_state=tr.next_state, release=1, change=0)
                    else:
                        faulty.transitions[st][c] = Transition(next_state=st, release=0, change=0)
                    overpay_found = True
                    break
            if overpay_found:
                break
        if not overpay_found:
            # Fallback: corrupt release on max_coin from last_state
            faulty.transitions[last_state][max_coin] = Transition(next_state=last_state, release=0, change=0)

    elif fault_type == ErrorCategory.OUTPUT_ONE_CLOCK_LATE:
        # Convert a Mealy release transition into a Moore-like extra delayed state
        delay_state = "S_DELAY_REL"
        if delay_state not in faulty.states:
            faulty.states.append(delay_state)
        faulty.transitions[delay_state] = {
            c: Transition(next_state=faulty.reset_state, release=1, change=0) for c in faulty.coins
        }
        replaced = False
        for st in reversed(faulty.states):
            if st == delay_state:
                continue
            for c in sorted(faulty.coins, reverse=True):
                if faulty.transitions[st][c].release == 1:
                    faulty.transitions[st][c] = Transition(next_state=delay_state, release=0, change=0)
                    replaced = True
                    break
            if replaced:
                break

    return faulty


class FaultInjectionTestProvider(BaseAIProvider):
    """Deterministic offline test provider for verifying the repair loop & pipeline.

    IMPORTANT: Strictly for software testing and fault-recovery validation.
    Outputs are tagged `is_synthetic_test=True` and MUST NOT be reported as
    empirical LLM evaluation results.
    """

    provider_name = "fault_injection_test"
    model_name = "deterministic-fault-injector"
    model_version = "test-harness-v1"
    is_synthetic_test = True

    def __init__(self, initial_fault: ErrorCategory, repairs_needed: int = 1):
        self.initial_fault = initial_fault
        self.repairs_needed = max(0, repairs_needed)

    def generate(
        self,
        system_prompt: str,
        messages: List[Dict[str, str]],
        task: Optional[VendingTask] = None,
        attempt_idx: int = 0,
    ) -> LLMResponse:
        if task is None:
            raise ValueError("FaultInjectionTestProvider requires 'task' to construct test designs.")
        canonical = build_hand_state_table(task)
        if attempt_idx < self.repairs_needed:
            table = inject_fault_into_table(canonical, self.initial_fault)
        else:
            table = canonical

        payload = table.to_dict()
        payload["state_diagram_summary"] = f"Synthetic test table (attempt {attempt_idx}, fault={self.initial_fault.value})"
        raw = json.dumps(payload, indent=2)
        return LLMResponse(
            raw_text=raw,
            parsed_json=payload,
            provider=self.provider_name,
            model_name=self.model_name,
            model_version=self.model_version,
            latency_ms=1.0,
            is_synthetic_test=True,
        )


def create_provider(
    provider: str,
    model_name: Optional[str] = None,
    api_key: Optional[str] = None,
    base_url: Optional[str] = None,
) -> BaseAIProvider:
    """Factory function to instantiate the requested AI model backend."""
    p = provider.lower().strip()
    if p == "gemini":
        return GeminiProvider(model_name=model_name or "gemini-2.5-flash", api_key=api_key)
    if p == "openai":
        return OpenAICompatibleProvider(model_name=model_name or "gpt-4o-mini", api_key=api_key, base_url=base_url)
    if p == "anthropic":
        return AnthropicProvider(model_name=model_name or "claude-3-5-sonnet-latest", api_key=api_key)
    if p == "ollama":
        return OllamaProvider(model_name=model_name or "llama3.1", base_url=base_url or "http://localhost:11434")
    raise ValueError(f"Unknown provider '{provider}'. Choose from: gemini, openai, anthropic, ollama.")
