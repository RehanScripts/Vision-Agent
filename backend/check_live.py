"""
Checks that live coaching will work with the keys in .env:

    python -m backend.check_live

Makes one small request to Stream and has one short exchange with Gemini, using
the same model and settings as a real session.
"""

from __future__ import annotations

import asyncio
import logging
import sys
from collections.abc import Awaitable, Callable

from .core.config import live_cfg


async def check_keys() -> str:
    if live_cfg.missing_keys:
        raise RuntimeError(f"add {', '.join(live_cfg.missing_keys)} to .env")
    return "all three set"


async def check_stream() -> str:
    from getstream import AsyncStream

    async with AsyncStream(live_cfg.stream_api_key, live_cfg.stream_api_secret) as client:
        app = (await client.get_app()).data.app
    return f'connected to "{app.name}"'


async def check_gemini() -> str:
    from .services.agent import build_llm

    heard = asyncio.Event()

    def on_speech(kind: str, _: object) -> None:
        if kind == "agent_text":
            heard.set()

    llm = build_llm(interruptions=True, on_speech=on_speech)
    try:
        await llm.connect()
        async for _ in llm.simple_response("Say the word ready."):
            pass
        await asyncio.wait_for(heard.wait(), timeout=20)
    except TimeoutError:
        raise RuntimeError("connected, but the model never spoke") from None
    finally:
        await llm.close()
    return f"{live_cfg.gemini_model} answered"


CHECKS: list[tuple[str, Callable[[], Awaitable[str]]]] = [
    ("Keys", check_keys),
    ("Stream", check_stream),
    ("Gemini", check_gemini),
]


async def main() -> int:
    logging.disable(logging.CRITICAL)
    for name, check in CHECKS:
        try:
            print(f"  ok    {name}: {await check()}")
        except Exception as exc:
            reason = str(exc).strip().splitlines()[0] if str(exc).strip() else type(exc).__name__
            print(f"  FAIL  {name}: {reason[:300]}")
            if name == "Gemini":
                print(
                    "        If the model was retired, set GEMINI_LIVE_MODEL in .env. Current models:\n"
                    "        https://ai.google.dev/gemini-api/docs/deprecations"
                )
            return 1
    print("\nLive coaching is ready.")
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
