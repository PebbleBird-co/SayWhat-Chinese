# SayWhat ? Backend

SayWhat converts vague workplace feedback into a cautious, structured analysis and a limited,
actionable reply. It supports boss, client, product manager, advisor, and reviewer contexts in
Chinese (`zh-CN`) and English (`en`).

## Architecture

The FastAPI routes validate requests and delegate to focused services. Prompt builders apply role,
tone, and strategy rules. A replaceable `LLMProvider` calls an OpenAI-compatible chat-completions
API, validates structured JSON with Pydantic, and retries transient failures. Safety processing
softens hidden-intent certainty and rejects adversarial language, sensitive inference, unsupported
deadlines, and excessive commitments. Request middleware adds IDs and structured access logs.

The provider prefers JSON Schema structured output and falls back once to `json_object` when an
OpenAI-compatible service rejects the schema response format. Pydantic validation remains required
after either format.

```text
FastAPI route -> Pydantic validation -> service -> prompt -> LLMProvider
              <- error handling <- safety <- structured parser <- provider
```

There is no database, authentication, conversation history, RAG, or persistent user data.

## Local Setup

```bash
cd backend
python -m venv .venv
```

Windows:

```powershell
.venv\Scripts\activate
```

macOS/Linux:

```bash
source .venv/bin/activate
```

Install and configure:

```bash
pip install -r requirements.txt
cp .env.example .env
```

On Windows, create `.env` from `.env.example` using Explorer or PowerShell. Fill in the three LLM
values before starting outside the test environment.

Run:

```bash
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

OpenAPI documentation is available at `http://localhost:8000/docs`.

## Environment Variables

| Variable | Default | Purpose |
|---|---:|---|
| `APP_ENV` | `development` | `development`, `test`, or `production` |
| `APP_HOST` | `0.0.0.0` | Documented application host |
| `APP_PORT` | `8000` | Documented application port |
| `APP_LOG_LEVEL` | `INFO` | Structured log level |
| `LLM_API_KEY` | required | Provider API key; never logged |
| `LLM_BASE_URL` | required | OpenAI-compatible base URL, normally ending in `/v1` |
| `LLM_MODEL` | required | Provider model name |
| `LLM_TIMEOUT_SECONDS` | `30` | Request timeout |
| `LLM_MAX_RETRIES` | `2` | Transient retry count, maximum 2 |
| `MAX_INPUT_CHARS` | `1500` | Maximum feedback length |
| `RATE_LIMIT_REQUESTS` | `20` | Combined analyze/reply requests per client IP |
| `RATE_LIMIT_WINDOW_SECONDS` | `60` | Rate-limit window |
| `ALLOWED_ORIGINS` | local ports 3000, 5173 | Comma-separated CORS origins |

Production fails clearly at startup if `LLM_API_KEY`, `LLM_BASE_URL`, or `LLM_MODEL` is missing.
Development can start without them so the local frontend may supply request-scoped credentials;
requests without either configuration return `503`. Wildcard CORS origins are rejected because
credentials are enabled.

## API

### Health

```http
GET /api/v1/health
```

```json
{"status":"ok","service":"clarify-feedback-backend"}
```

The health endpoint does not call the LLM and is not rate limited.

### Analyze Feedback

```http
POST /api/v1/analyze
Content-Type: application/json
```

```json
{
  "feedback": "This page still does not feel right. Make it more premium.",
  "speaker_role": "boss",
  "task_context": "design",
  "reply_tone": "professional",
  "reply_strategy": "confirm_and_execute",
  "language": "en"
}
```

```json
{
  "explicit_requests": ["Revise the page presentation."],
  "possible_directions": [
    {
      "direction": "The visual hierarchy may need stronger differentiation.",
      "basis": "The quality request does not define a visual criterion.",
      "confidence": "medium"
    }
  ],
  "confirmation_gaps": ["Which page area should be prioritized?"],
  "recommended_reply": "I will first prepare one focused visual direction while keeping the layout unchanged. Does that scope work?",
  "reply_strategy": "confirm_and_execute",
  "assumptions_notice": "The following is a communication hypothesis based on the provided feedback, not a claim about the speaker's true intention.",
  "meta": {
    "request_id": "uuid",
    "model": "configured-model",
    "language": "en",
    "processing_ms": 500
  }
}
```

### Regenerate Reply

```http
POST /api/v1/reply
Content-Type: application/json
```

```json
{
  "feedback": "This page still does not feel right. Make it more premium.",
  "explicit_requests": ["Revise the page presentation."],
  "possible_directions": ["The visual hierarchy may need stronger differentiation."],
  "confirmation_gaps": ["Which page area should be prioritized?"],
  "speaker_role": "boss",
  "task_context": "design",
  "reply_tone": "polite",
  "reply_strategy": "clarify_first",
  "language": "en"
}
```

This endpoint generates only a new `recommended_reply`; it does not rerun the full analysis.

For the local frontend, either configure the provider in `.env` or supply all three temporary
request headers: `X-LLM-API-Key`, `X-LLM-Base-URL`, and `X-LLM-Model`. Header credentials are used
only for that request and are never persisted or logged. Custom remote base URLs must use HTTPS;
HTTP is accepted only for localhost development.

Errors use one schema and never expose provider details, prompts, or stack traces:

```json
{
  "error": {
    "code": "INVALID_INPUT",
    "message": "Input should be a valid speaker role.",
    "request_id": "uuid"
  }
}
```

Possible status codes include `422`, `429`, `502`, `503`, and `500`. A rate-limited response also
includes a `Retry-After` header. Every response includes `X-Request-ID`.

## Testing

Tests do not require an API key or network access. Providers and HTTP transport are mocked.

```bash
cd backend
pytest
```

Optional syntax check:

```bash
python -m compileall app tests
```

## Docker

From the repository root:

```bash
docker build -t clarify-feedback-backend ./backend
docker run --env-file ./backend/.env -p 8000:8000 clarify-feedback-backend
```

The image runs Uvicorn as the non-root `clarify` user and does not copy tests, `.env`, or caches.

## Current MVP Limitations

- The rate limiter is stored in process memory. Limits are not shared across workers or instances
  and reset whenever the process restarts. Redis is intentionally not included.
- No authentication, persistence, history, file handling, streaming, analytics, or admin UI exists.
- Provider compatibility requires an OpenAI-compatible `/chat/completions` endpoint with JSON
  object output. JSON Schema is preferred and automatically falls back when unavailable.
- Chinese and English are supported explicitly; other languages are rejected.
- Reply quality and processing time depend on the configured provider and model.

## Safety

SayWhat produces communication hypotheses and execution suggestions. It does not determine a speaker's real intention, psychological state, or personality. Important decisions should be confirmed directly with the speaker.

Generated content is checked for hidden-intent certainty, insults, psychological profiling,
adversarial suggestions, unsupported deadlines, and broad commitments. Safety failure allows one
regeneration attempt before a controlled `502` response.

## Implementation Notes

- `plan.md` was not present in the supplied workspace; implementation followed the root
  `plan(1).md` file without renaming it.
- Provider output items over 1,000 characters are treated as excessively long. The plan requires a
  limit but does not define a numeric threshold.
- Uniform API error bodies were finalized in Phase 5. Unknown routes use `INVALID_INPUT`; unexpected
  failures use `INTERNAL_ERROR`.
- Development may start without environment-level LLM credentials to support the local frontend's
  request-scoped connection settings. Production retains strict startup validation.
- The 25 golden cases are deterministic structural tests with mocked provider output. The separate
  50-output manual release evaluation remains a pre-release activity.
