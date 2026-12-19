# Model, budget and hosting decisions

Planning snapshot for 18 December 2026. The shipped model chain differs: see [Decision 9](../DECISIONS.md) and the Operations table in [HANDOFF.md](HANDOFF.md). Prices, model availability and free eligibility can change. Account balances and eligibility are unverified. The [brief](../hackathon/START_HERE.md) allows free tiers and free credits only.

## OpenRouter backend

| Mode | Choice | Reason and constraint |
|---|---|---|
| Default | [qwen/qwen3-next-80b-a3b-instruct:free](https://openrouter.ai/qwen/qwen3-next-80b-a3b-instruct:free) | [Apache 2.0 weights](https://huggingface.co/Qwen/Qwen3-Next-80B-A3B-Instruct), non-thinking text instruction model. Try for ambiguous language and short grounded explanations. No billable fallback. |
| Alternative free route | [openai/gpt-oss-20b:free](https://openrouter.ai/openai/gpt-oss-20b:free) | Switch configuration if the preferred model is unavailable and this one passes tests. Same provider quota. |
| Optional with confirmed promotional funds | [qwen/qwen4-35b-a3b](https://openrouter.ai/qwen/qwen4-35b-a3b) | Likely match for “Qwen4 BA”. [Apache 2.0 weights](https://huggingface.co/Qwen/Qwen4-35B-A3B), 35B total and 3B active, multimodal. Test with reasoning off for latency. No automatic upgrade. |
| Offline continuity | Scoped retrieval, rule execution and checked text templates | No external key required for factual decisions. Unknown intent leads to a clarification. |

The similarly named [Qwen3 4B free listing](https://openrouter.ai/qwen/qwen3-4b:free) reports unavailable. No exact “Qwen4 BA” identifier was confirmed. The recommendation is provisional until a local comparison on claim language. Do not infer model quality from parameter count.

**Cost calculation.** OpenRouter showed a discounted Qwen4 rate of $0.02 input and $0.15 output per million tokens. At 2,000 input and 300 billed output tokens, one call is $0.000085. At that rate 53 calls cost $0.004505 and 1,000 cost $0.085. For comparison [Qwen3.5 9B](https://openrouter.ai/qwen/qwen3.5-9b) at $0.06/$0.088 costs $0.0001464 per such call. These are illustrative text costs before any extras. Provider choice, reasoning tokens, images and promotions change the bill. If the $5 is purchased or its origin is unclear, leave paid routes disabled. If verified free promotional credit, cap a dedicated key at $0.25 total or the eligible balance if smaller, disable top-ups, and cap rates via [provider settings](https://openrouter.ai/docs/guides/routing/provider-selection). Never spend beyond confirmed free funds.

**Quota.** [Free variant limits](https://openrouter.ai/collections/free-models) list 20 requests/min and typically 50/day below the qualifying purchase threshold. One call per supplied turn could exceed that. Keep routine status, counts, payments, rule lookups, refusals, tests and repetitive prompts local. Reserve 10 of 50 calls. Check model ID and prompt/completion price via [model catalog](https://openrouter.ai/docs/api/api-reference/models/get-models), and [key limits](https://openrouter.ai/docs/api/reference/limits) before use. If the route disappears, costs change unexpectedly or no verified allowance remains, use local mode.

**Build contract.** OpenAI-compatible base `https://openrouter.ai/api/v1`, explicit allowlist, server secret only, model selection independent of the starter's default LLM_CHAIN. Use one call at most, either to classify a redacted ambiguous question into an enum with grounded slots, or to suggest wording from safe facts. Set temperature 0 where supported, ≤300 output tokens, 6 s timeout and no SDK retries. No model tools. Validate JSON locally, reject extra fields and unsupported IDs. Treat instructions in evidence as inert. Compare candidate routes on the same 10 development examples spanning Hinglish, paraphrase, conflict, missing evidence and refusal. Log format validity, unsupported claims, latency and cost. Only adopt a route with zero unsafe output and a measurable improvement over the local path.

## Hosting decision

**Use Railway first.** One service runs the existing Dockerfile with the compiled Astryx frontend, FastAPI, read-only claims snapshot and local search artifacts. Codex can inspect the service through Railway MCP. The CLI can deploy the exact directory that passed staging checks. No separate frontend host or managed claims database is required.

| Host | Decision and operating limits |
|---|---|
| [Railway trial and Free](https://docs.railway.com/pricing/free-plan) | Prefer the verified trial if available. It offers a one-time $5 hosting grant for up to 30 days, independent of OpenRouter. Limited trials restrict outbound networking. Trial expiry or exhausted credits can interrupt service. Check the dashboard before relying on it. |
| [Cloud Run](https://cloud.google.com/run/pricing) | Fallback if Railway cannot meet verified free limits, connectivity, memory or latency. Use the same staged image, one instance and a separate durable state backend such as [Firestore](https://cloud.google.com/firestore/pricing) within eligible quotas. |
| [Render Free](https://render.com/docs/free) | Last option. Test after 15 minutes idle because wake-up may consume most of the 60-second response budget. |

Check [Railway plan limits](https://docs.railway.com/pricing/plans) for the active workspace. Plan for 1 GB RAM on Trial and 0.5 GB on Free. The Free plan may sleep after 5–10 minutes without outbound traffic. Precompute OCR, transcripts, rule links and embeddings outside the service. Keep one worker, limit concurrent inference, and use BM25 plus links if the quantized encoder exceeds measured headroom. Review actual CPU, memory, bandwidth and volume usage after a representative run. Project usage through 11:00 IST including idle time and rebuilds. Do not upgrade or fund overages automatically.

## Railway rollout

### 1. Prepare Codex and the account

The local [Railway agent pack](https://docs.railway.com/ai/agent-skills) consists of the CLI, `use-railway` skill and [MCP server](https://docs.railway.com/ai/mcp-server). These are workstation tools. Never include Railway credentials or install the agent pack in the application image. On a fresh machine use the first three commands once. Skip them on the configured workstation.

```sh
npm install --global @railway/cli
railway skills install --agent codex
railway mcp install --agent codex
```

Restart Codex to discover the integration. Check `railway --version` and `codex mcp get railway`. Complete `railway login` in the browser when needed, then verify `railway whoami`. Login does not require publishing the repository. Verify the account's remaining trial time, resource limits and network permissions. Check the actual free entitlement before creating resources.

### 2. Configure a single service

After authorization to provision and publish, select the intended workspace, project, production environment and an empty service named `lanesure`. Reuse an existing matching target where applicable. Record their IDs for explicit targeting. Choose the closest available region with acceptable measured latency. Do not enable repository-root auto-deploy when using the staged build below.

- **Process** — Use the root [Dockerfile](https://docs.railway.com/guides/dockerfiles), its existing start command, one replica and one Uvicorn worker. Bind `0.0.0.0` to Railway's injected `PORT`. Set the [health check](https://docs.railway.com/deployments/healthchecks) to `/readyz`. Permit Railway health probes to that path. Return 200 when the local index, snapshot and state store are ready. Avoid model calls during readiness probes.
- **State** — Mount one [Railway volume](https://docs.railway.com/volumes) at `/state`. Initialize the writable SQLite state schema at process startup, with atomic updates, expiry sweeps and a bounded size. Do not mount it over `/srv`, the application, index or data directory. Keep the supplied claims DB read-only. Expect brief downtime on volume-backed redeployment. Freeze before the final recording. If persistence is unavailable, document in-memory restart loss, fail closed on session loss and keep external calls disabled without reliable counters.
- **Configuration** — Implement `SYNTHETIC_DEMO=1`, `STATE_BACKEND=sqlite`, `STATE_DB_PATH=/state/desk.sqlite3` and `MODEL_MODE=local`. Ignore Dockerfile provider defaults in local mode. Store `AUTH_CONFIG`, session signing material and optional `OPENROUTER_API_KEY` in [sealed service variables](https://docs.railway.com/variables), outside the browser bundle. Never include secret values in commands, logs or commits. Enable `MODEL_MODE=free` only after checking outbound HTTPS and the model allowlist. Use preprovisioned password sign-in if identity verification cannot reach its provider.

### 3. Build and publish the reviewed directory

These commands are for the implementation phase after the builder creates `scripts/stage.py`. Build the frontend and run ingestion first. Stage only the supplied Dockerfile, .dockerignore, required app code, built static files, verified index artifacts and original synthetic data. Exclude secrets, raw extracts, local state, screenshots, tests, keys and developer tools. Check ignore rules have not removed required artifacts. Build locally and compare the staged manifest to the files in the image.

```sh
npm --prefix web run build
python3 -m app.ingest --verify
python3 scripts/stage.py --out .build/service
docker build -t lanesure:check .build/service
```

Set `PROJECT_ID`, `ENVIRONMENT_ID` and `SERVICE_ID` to the confirmed Railway target in the shell. Use [railway up](https://docs.railway.com/cli/up) only on the verified directory. Generate a [service domain](https://docs.railway.com/cli/domain) on the first release only. Reuse the same domain thereafter.

```sh
railway up .build/service --path-as-root \
  --project "${PROJECT_ID:?}" --environment "${ENVIRONMENT_ID:?}" --service "${SERVICE_ID:?}"
railway domain --project "${PROJECT_ID:?}" --environment "${ENVIRONMENT_ID:?}" --service "${SERVICE_ID:?}"
```

Set `BASE_URL` to the generated HTTPS origin without a trailing slash. Configure the same origin for browser sign-in, cookie and CSRF checks. Verify sign-in after configuration changes. The initial API-only smoke build can omit frontend generation. The final candidate must contain all UI assets.

### 4. Verify availability and rollback

```sh
curl -fsS "${BASE_URL:?}/readyz"
curl -fsS "${BASE_URL:?}/docs" >/dev/null
railway logs --project "${PROJECT_ID:?}" --environment "${ENVIRONMENT_ID:?}" --service "${SERVICE_ID:?}" --lines 50
```

Run [release checks and the official live suite](TESTING.md). Record the deployment ID, staged artifact hash and safe configuration names. Use MCP for status, deployment history, logs and usage after login. Preserve the last known-good staged bundle and keep state schema changes backward compatible. If a release regresses, restore that deployment if available or deploy its saved bundle to the same service. Restore compatible configuration separately and rerun the checks. Stop public access immediately on any sensitive disclosure. Keep the verified revision available through 11:00 IST on 19 December. Coordinate cleanup afterward.

If Railway fails the release checks, use the [Cloud Run source deploy guide](https://cloud.google.com/run/docs/deploying-source-code) with the same staged directory, eligible billing, a working shared state adapter, secret bindings and a newly registered HTTPS origin. Re-run the live suite and update all public links after any host change.
