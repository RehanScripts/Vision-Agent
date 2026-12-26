SpeakAI is a public speaking coach: a Next.js frontend in `src/` and a FastAPI backend in `backend/`.

## Frontend
- Next.js App Router, TypeScript, Tailwind CSS v4, Framer Motion. Dark theme only.
- Combine class names with `cn()` from `src/lib/utils.ts`.
- `src/lib/types.ts` mirrors `backend/core/models.py`. Change them together.
- Scenario names in `src/lib/scenarios.ts` must match `backend/processing/coaching.py`.
- Something that can't be measured is `null` and shown as "–", never 0.
- Metric colours come from `src/lib/metrics.ts`.

## Backend
- Run from the repository root: `python -m backend.server`.
- Only `services/agent.py`, `services/ai_service.py` and `processing/processor.py` may import
  the Vision Agents SDK, and `server.py` must not load it at import time. The demo and uploads
  work without it.
- The SDK is pinned. Before upgrading it, run `backend/tests/test_live_session.py`.
- Scores must not depend on resolution: use ratios, angles or blendshapes, never pixels.

## Before committing
`npm run lint && npm run typecheck && npm test && npm run build`
`ruff check backend && pytest`
