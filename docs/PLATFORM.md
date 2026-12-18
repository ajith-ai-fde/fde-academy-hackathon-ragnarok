# Model, budget and hosting decisions

Planning snapshot for 18 December 2026. Prices, model availability and free eligibility can change. No account was queried and no charge was incurred by these estimates. The [brief](../hackathon/START_HERE.md) allows free tiers and free credits only.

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

## Hosting comparison

| Option | Fit | Decision |
|---|---|---|
| [Google Cloud Run](https://cloud.google.com/run/pricing), Mumbai | One Docker service for FastAPI, local SQLite, static React and HTTPS. Request-based monthly free discount uses Tier 1 prices for 180,000 vCPU-s, 360,000 GiB-s and 2M requests across a billing account. | First choice when covered. Verify regional pricing and unused credit. |
| [AWS Amplify Hosting](https://aws.amazon.com/amplify/pricing/) | Good static frontend, additional backend integration for this Python container. [CloudFront](https://aws.amazon.com/cloudfront/) is an AWS CDN. | Extra deployment and identity configuration offer little benefit here. |
| [Render Free](https://render.com/docs/free) | Docker fallback with limited resources and spin-down after 15 idle minutes. | Use if Google setup blocks progress. Measure cold latency under the 60 s ceiling and use a smaller lexical build if necessary. |

Example load of 1,000 requests × 3 active seconds at 1 vCPU and 1 GiB is about 3,000 vCPU-s and 3,000 GiB-s before starts and overhead. No guaranteed zero bill. Check Cloud Build, Artifact Registry, secrets, logging and egress separately. Prefer an unupgraded eligible trial or verified unused free limits. [Budget alerts](https://cloud.google.com/billing/docs/how-to/budgets) do not stop charges. Disable paid overage paths where available and switch hosts if coverage cannot be established.

## Build and rollout runbook

1. Check the project, billing, region, service permissions and source build access early. Use the [source deploy guide](https://cloud.google.com/run/docs/deploying-source-code) and [Secret Manager integration](https://cloud.google.com/run/docs/configuring/services/secrets). Grant a dedicated runtime identity access only to required secret versions and the application state store. Register the actual HTTPS origin in the sign-in provider after first deploy.
2. Use a separate [Firestore](https://cloud.google.com/firestore/pricing) database within verified free allowance for shared opaque sessions, minimal conversation slots, deduplication and quota counters. Free quota includes 50,000 reads and 20,000 writes/day for one eligible database. Server-only access. Enforce expiry on reads and remove expired state with a bounded sweep. No raw answers. For local runs use an isolated in-memory store and one process. If using ephemeral state for the demo, document restart loss, fail closed on session loss and ask for the claim again. Single-instance settings cannot guarantee persistence.
3. Build Vite into app/static and generate sanitized offline index artifacts before Docker build. Stage only the supplied Dockerfile, .dockerignore, necessary app files, vetted built assets and synthetic data. Exclude every .env, raw extract, password derivative, test file, benchmark key, local credential and screenshot. Keep only the original protected kit files in their supplied form. Check that DATA_DIR overrides bypass mismatched artifacts. Smoke-test the staged image without network dependencies for search.
4. Example [deployment command](https://cloud.google.com/sdk/gcloud/reference/run/deploy) from a configured shell after implementing the staging script and auth settings. Variables refer to identity and secret resources, never secret values. For a no-key build omit the OpenRouter binding and use local mode.

```sh
python3 scripts/stage.py --out .build/service
gcloud run deploy fde-academy-hackathon-ragnarok \
  --source .build/service --region asia-south1 --allow-unauthenticated \
  --service-account "$RUNTIME_SA" --cpu 1 --memory 1Gi \
  --min-instances 0 --max-instances 1 --concurrency 4 --timeout 60s \
  --set-env-vars "SYNTHETIC_DEMO=1,MODEL_MODE=free,STATE_BACKEND=firestore" \
  --set-secrets "OPENROUTER_API_KEY=lanesure-router:1,AUTH_CONFIG=lanesure-auth:1"
```

5. Probe readiness, UI assets, sign-in, docs, public ask, voice, cross-user denial, follow-up and quota exhaustion. Measure cold start, peak RSS and 4-way concurrent calls. Disable heavy models before increasing allocation. Check actual costs after the first deployment and the full run. Preserve the last verified revision and [roll traffic back](https://cloud.google.com/run/docs/rollouts-rollbacks-traffic-migration) on a leak, timeout or regression. Re-run the live suite after any change. Keep the service reachable through 11:00 IST. After the review window, arrange teardown of temporary services, stored sessions, credentials and unused images with the owner.
