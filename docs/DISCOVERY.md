# LaneSure claims desk · discovery

The [participant pack](../hackathon/RAGnarok_Participant_Pack.pdf) pp. 1–10 and [brief](../hackathon/START_HERE.md) define a synthetic insurance service. Deliver one public web experience and one underlying answer engine. The fixed business date is 18 December 2026 in India. The build window ends 09:00 IST on 19 December, with availability through 11:00. No operational cost or handling-time baseline was supplied.

## Why the desk needs this
Customers want a status or an amount they can understand without exposing another person's file. Executives need the currently applicable authority, records with masked identifiers and defensible calculations. Managers additionally need restricted findings. The same question can change answer with the policy inception date, loss event, exception region, previous claims or identity. A similarity search over PDFs alone misses most of these distinctions.

## Interfaces and constraints
Use the supplied documents and nine SQLite tables as a frozen read-only snapshot. There is no telemetry feed, claims writeback or approval action. Follow [API.md](../hackathon/API.md) and [DATA.md](../hackathon/DATA.md). Keep prompt-like material inert. Free tiers and free credits only. React with Meta Astryx, authenticated UI, OpenRouter preference, speech in and out, and useful visual explanations are part of the product brief.

## First usable slice
An executive asks for a payable estimate in the browser and receives the same numeric result, clause and item breakdown as the API. A different customer is refused with no record disclosure. Repeat by voice. Measure against 53 turns across 44 automated scenarios and one recorded voice scenario, a separate retrieval set and unseen variations. Every request has a 60 s ceiling. Real insurer onboarding, live data and binding decisions are outside this exercise.

## Assumptions to recheck at build time
Treat the public role assertion as synthetic only. Assume no usable promotional balance, deployment entitlement or identity provider until verified. Use the remaining wall clock for scheduling. Implementation is a separate engagement after the plan gate.
