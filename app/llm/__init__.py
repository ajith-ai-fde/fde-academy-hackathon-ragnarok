"""Language model layer (SYS-12): an OpenRouter tool-calling orchestrator over the deterministic engines.

The local engine stays the source of truth. The model writes prose and chooses engine tools; `value`, `sources` and
`refused` always come from engine results, and every failure falls back to the local answer.
"""
