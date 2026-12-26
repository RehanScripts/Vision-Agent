# SpeakAI

[![CI](https://github.com/RehanScripts/Vision-Agent/actions/workflows/ci.yml/badge.svg)](https://github.com/RehanScripts/Vision-Agent/actions/workflows/ci.yml)

**A public speaking coach that joins your video call.** It listens, watches, talks back, and measures your pace, filler words, eye contact and posture while you speak.

![Dashboard with live metrics, conversation and feedback](docs/dashboard.png)
<sub>The dashboard during the built-in demo, which uses simulated data.</sub>

## What it does

- **Talks with you.** An AI agent joins a [Stream](https://getstream.io/video/) video call as a participant, and hears, sees and answers you through Gemini Live.
- **Measures you.** MediaPipe scores eye contact, posture, head stability and expression five times a second. Pace and filler words come from the live transcript and your microphone.
- **Plays a role.** Five scenarios: interviewer, investor, MUN committee chair, audience, or free practice.
- **Quotes real numbers.** The coach reads your measurements through a function call. If something isn't being measured, it is told so instead of being left to guess.
- **Scores recordings.** Upload a video and get a timeline of the same visual scores.
- **Tracks progress.** Sessions are charted over time and stored only in your browser.

![Scores over time for an uploaded recording](docs/recording.png)
<sub>A test recording of a drawn figure that looks away from 0:06 to 0:11 and drops a shoulder at 0:17. Both show up.</sub>

## Quick start

You need **Node.js 20.9+** and **Python 3.11–3.13**. The demo and recording analysis need no API keys.

**1. Backend**, from the repository root:

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r backend/requirements.txt
python -m backend.server
```

**2. Frontend**, in a second terminal:

```bash
npm install
npm run dev
```

Open <http://localhost:3000> and choose **Watch the demo**.

### Turn on live coaching

1. Copy `.env.example` to `.env`.
2. Add a key and secret from [Stream](https://dashboard.getstream.io) and a key from [Google AI Studio](https://aistudio.google.com/apikey).
3. Check them. This has one short exchange with each service:

   ```bash
   python -m backend.check_live
   ```

4. Restart the backend. On the dashboard, choose **Join call**, then **Start session**.

## How it works

```mermaid
flowchart LR
    You((You)) <-->|WebRTC| Stream[Stream Video call]
    Stream <--> Agent[Vision Agent]
    Agent <-->|audio, video, tool calls| Gemini[Gemini Live]
    Agent -->|frames| MP[MediaPipe scoring]
    Agent -->|audio and transcript| Speech[Pace and fillers]
    MP --> API[FastAPI]
    Speech --> API
    API -->|WebSocket| UI[Next.js dashboard]
    UI -->|uploaded video| API
```

Media travels over WebRTC and never through the app's own WebSocket, which carries only metrics, transcript, chat and status.

**Scores don't depend on your camera.** Every visual score is built from ratios, angles and blendshapes. An earlier version measured pixels, so the same person looking away scored 100% at 320×240 and 30% at 1920×1440.

**Nothing is assumed to work.** The backend counts video, audio and the model as healthy only while data is arriving on them. Anything it can't measure is shown as "–", never as zero.

**The coach doesn't talk over you.** Turns end after a 1.5 second pause, or 3 seconds with *Let the coach speak up* switched off.

| Part | Built with |
|---|---|
| Frontend | Next.js 16, React 19, TypeScript, Tailwind CSS 4, Framer Motion, Recharts |
| Backend | Python, FastAPI, WebSockets |
| Agent | [Vision Agents SDK](https://github.com/GetStream/Vision-Agents), Stream Video, Gemini Live |
| Vision | MediaPipe Face Landmarker and Pose Landmarker, PyAV, OpenCV |

## Project structure

```
backend/
├── server.py               REST and WebSocket endpoints
├── check_live.py           Tests your API keys
├── core/                   Configuration, data models, session state and health
├── processing/
│   ├── frame_analysis.py   One frame → scores
│   ├── video_analysis.py   Uploaded recordings
│   ├── processor.py        Live video, plugged into the agent
│   ├── speech.py           Pace and filler words
│   ├── feedback.py         Rule-based tips
│   ├── coaching.py         Persona, scenarios and prompts
│   └── conversation.py     Transcript, typed chat and nudges
├── services/               Live agent, live session, demo session
├── models/                 MediaPipe model files
└── tests/
src/
├── app/                    Pages
├── components/             Panels, charts and UI parts
├── hooks/                  WebSocket stream and server status
└── lib/                    Session storage, recording, analytics and scenarios
```

## Tests

```bash
npm run lint && npm run typecheck && npm test

pip install -r backend/requirements-dev.txt
ruff check backend && pytest
```

The live session is tested against the real Vision Agents SDK, with only the Stream call and the Gemini connection faked. The vision tests use a drawn person, so there are no photos of anyone in this repository.

## Limitations

- Scores are hand-tuned heuristics for practice. They haven't been validated against human ratings.
- Glasses, poor light and cameras far off to one side make eye contact less reliable.
- Filler counts depend on the transcript, and Gemini sometimes tidies an "um" away. "Like" counts only when set off by commas.
- Uploaded recordings are scored on visuals only, not pace or filler words.
- There are no user accounts, so run it locally or put it behind your own sign-in. Anyone who can reach the backend can use your API quota.

## Privacy

Uploaded videos are analysed on your own server and deleted straight afterwards. In a live session, audio and video go to Stream and Google. MediaPipe itself processes images on your machine and sends Google only [performance and usage metrics](https://developers.google.com/edge/mediapipe/solutions/privacy).
