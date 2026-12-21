"""Lightweight in-process observability metrics."""

from __future__ import annotations

import threading
import time
from collections import defaultdict


class MetricsRegistry:
    """Thread-safe counters and latency totals exported as Prometheus text or JSON."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._started_at = time.monotonic()
        self._requests_total: dict[tuple[str, str, int], int] = defaultdict(int)
        self._duration_ms_sum: dict[tuple[str, str], float] = defaultdict(float)
        self._duration_ms_count: dict[tuple[str, str], int] = defaultdict(int)
        self._errors_total: int = 0
        self._assistant_total: dict[str, int] = defaultdict(int)
        self._groq_tokens_prompt: int = 0
        self._groq_tokens_completion: int = 0
        self._groq_tokens_total: int = 0

    def reset(self) -> None:
        with self._lock:
            self._started_at = time.monotonic()
            self._requests_total.clear()
            self._duration_ms_sum.clear()
            self._duration_ms_count.clear()
            self._errors_total = 0
            self._assistant_total.clear()
            self._groq_tokens_prompt = 0
            self._groq_tokens_completion = 0
            self._groq_tokens_total = 0

    def record_request(
        self, method: str, path: str, status_code: int, duration_ms: float
    ) -> None:
        key_full = (method.upper(), path, status_code)
        key_route = (method.upper(), path)
        with self._lock:
            self._requests_total[key_full] += 1
            self._duration_ms_sum[key_route] += max(0.0, duration_ms)
            self._duration_ms_count[key_route] += 1
            if status_code >= 500:
                self._errors_total += 1

    def record_unhandled_error(self) -> None:
        with self._lock:
            self._errors_total += 1

    def record_assistant_reply(self, mode: str) -> None:
        with self._lock:
            self._assistant_total[mode] += 1

    def record_groq_usage(
        self, prompt_tokens: int = 0, completion_tokens: int = 0, total_tokens: int = 0
    ) -> None:
        with self._lock:
            self._groq_tokens_prompt += max(0, int(prompt_tokens))
            self._groq_tokens_completion += max(0, int(completion_tokens))
            self._groq_tokens_total += max(0, int(total_tokens))

    def snapshot(self) -> dict:
        with self._lock:
            total_requests = sum(self._requests_total.values())
            total_duration = sum(self._duration_ms_sum.values())
            total_count = sum(self._duration_ms_count.values())
            by_status: dict[str, int] = defaultdict(int)
            for (_, _, status_code), count in self._requests_total.items():
                bucket = f"{status_code // 100}xx"
                by_status[bucket] += count

            return {
                "uptime_seconds": round(time.monotonic() - self._started_at, 2),
                "total_requests": total_requests,
                "errors_total": self._errors_total,
                "avg_latency_ms": round(total_duration / total_count, 2)
                if total_count
                else 0.0,
                "requests_by_status_class": dict(sorted(by_status.items())),
                "assistant_replies": dict(sorted(self._assistant_total.items())),
                "groq_tokens": {
                    "prompt": self._groq_tokens_prompt,
                    "completion": self._groq_tokens_completion,
                    "total": self._groq_tokens_total,
                },
            }

    def render_prometheus(self) -> str:
        lines: list[str] = []
        with self._lock:
            uptime = time.monotonic() - self._started_at
            lines.extend(
                [
                    "# HELP process_uptime_seconds Seconds since the metrics registry started.",
                    "# TYPE process_uptime_seconds gauge",
                    f"process_uptime_seconds {uptime:.2f}",
                    "# HELP http_requests_total Total HTTP requests processed.",
                    "# TYPE http_requests_total counter",
                ]
            )
            for (method, path, status_code), count in sorted(self._requests_total.items()):
                escaped_path = path.replace("\\", "\\\\").replace('"', '\\"')
                lines.append(
                    f'http_requests_total{{method="{method}",path="{escaped_path}",status="{status_code}"}} {count}'
                )

            lines.extend(
                [
                    "# HELP http_request_duration_ms_sum Total HTTP request duration in milliseconds.",
                    "# TYPE http_request_duration_ms_sum counter",
                    "# HELP http_request_duration_ms_count Total HTTP requests timed.",
                    "# TYPE http_request_duration_ms_count counter",
                ]
            )
            for (method, path), total_ms in sorted(self._duration_ms_sum.items()):
                escaped_path = path.replace("\\", "\\\\").replace('"', '\\"')
                count = self._duration_ms_count[(method, path)]
                lines.append(
                    f'http_request_duration_ms_sum{{method="{method}",path="{escaped_path}"}} {total_ms:.2f}'
                )
                lines.append(
                    f'http_request_duration_ms_count{{method="{method}",path="{escaped_path}"}} {count}'
                )

            lines.extend(
                [
                    "# HELP http_errors_total Total 5xx and unhandled errors.",
                    "# TYPE http_errors_total counter",
                    f"http_errors_total {self._errors_total}",
                    "# HELP assistant_replies_total Total AI Career Assistant replies by mode.",
                    "# TYPE assistant_replies_total counter",
                ]
            )
            for mode, count in sorted(self._assistant_total.items()):
                lines.append(f'assistant_replies_total{{mode="{mode}"}} {count}')
            lines.extend(
                [
                    "# HELP groq_tokens_total Total tokens reported by Groq API calls.",
                    "# TYPE groq_tokens_total counter",
                    f'groq_tokens_total{{kind="prompt"}} {self._groq_tokens_prompt}',
                    f'groq_tokens_total{{kind="completion"}} {self._groq_tokens_completion}',
                    f'groq_tokens_total{{kind="total"}} {self._groq_tokens_total}',
                ]
            )

        return "\n".join(lines) + "\n"


metrics = MetricsRegistry()
