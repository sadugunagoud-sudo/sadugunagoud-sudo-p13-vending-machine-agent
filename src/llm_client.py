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


def _http_post_json(url: str, payload: Dict[str, Any], headers: Dict[str, str], timeout: int = 90) -> Dict[str, Any]:
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            body = resp.read().decode("utf-8")
            return json.loads(body)
    except urllib.error.HTTPError as exc:
        err_body = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"HTTP {exc.code} from {url}: {err_body}") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"Network error contacting {url}: {exc.reason}") from exc


class GeminiProvider(BaseAIProvider):
    """Google Gemini REST API backend."""

    provider_name = "gemini"

    def __init__(self, model_name: str = "gemini-2.5-flash", api_key: Optional[str] = None, temperature: float = 0.2):
        self.api_key = api_key or os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
        if not self.api_key:
            raise ValueError("Missing GEMINI_API_KEY or GOOGLE_API_KEY environment variable.")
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
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{self.model_name}:generateContent?key={self.api_key}"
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
        resp_data = _http_post_json(url, payload, {"Content-Type": "application/json"})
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
