"""In-process pub/sub used by the SSE endpoint (single-instance deploys)."""
import asyncio
import json
import threading

_subs: set[tuple[asyncio.AbstractEventLoop, asyncio.Queue]] = set()
_lock = threading.Lock()


def subscribe() -> tuple[asyncio.AbstractEventLoop, asyncio.Queue]:
    sub = (asyncio.get_running_loop(), asyncio.Queue(maxsize=100))
    with _lock:
        _subs.add(sub)
    return sub


def unsubscribe(sub) -> None:
    with _lock:
        _subs.discard(sub)


def publish(kind: str, **data) -> None:
    """Thread-safe; never put PHI in the payload (ids and tiers only)."""
    msg = json.dumps({"type": kind, **data})
    with _lock:
        subs = list(_subs)
    for loop, q in subs:
        def _put(q=q):
            if not q.full():
                q.put_nowait(msg)

        loop.call_soon_threadsafe(_put)
