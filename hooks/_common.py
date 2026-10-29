"""Shared helpers for hooks-kit. Python stdlib only, no network, no subprocess, no git."""
import json
import sys

MAX_STDIN = 2_000_000  # chars; a hook never needs more than this


def read_event(stream=None):
    """Parse the hook event JSON from stdin. Returns a dict, or None if unusable."""
    stream = stream or sys.stdin
    try:
        raw = stream.read(MAX_STDIN)
        data = json.loads(raw)
    except Exception:
        return None
    return data if isinstance(data, dict) else None


def emit(obj):
    """Write a JSON object to stdout (the only thing a hook should print on exit 0)."""
    sys.stdout.write(json.dumps(obj, ensure_ascii=False))
    sys.stdout.write("\n")
    sys.stdout.flush()


def note(msg):
    """Diagnostics go to stderr; never print event content that may hold secrets."""
    sys.stderr.write(f"[hooks-kit] {msg}\n")
