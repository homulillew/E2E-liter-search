# Conversation Traces

This directory preserves the full Claude Code conversation traces that produced the
research deliverables in this repository. Each subdirectory is one session, identified
by its session UUID.

## 7206476e-c813-4c8b-82b9-ff5edb82298a

The session that produced the **Agent Search RL credit assignment** certified survey
report (run `run_9a86ced5-5c3e-4b94-8a9a-6d446edfb22d`).

Contents:

| Path | Description |
|------|-------------|
| `transcript.jsonl` | Full main-conversation transcript (JSONL, one event per line). ~7.0 MB. |
| `subagents/` | Sub-agent transcripts and metadata spawned during the session (9 agents). |
| `tool-results/` | Oversized tool-call outputs spillovered from the transcript (8 files). |

### How to read

- `transcript.jsonl` is the authoritative record — each line is a JSON object
  representing one message event (user, assistant, tool-call, or tool-result).
  Open it with any JSONL-aware tool; lines can be very long.
- `tool-results/*.txt` are referenced from the transcript when a tool's output
  exceeded the inline limit. They are plain text.
- `subagents/agent-*.jsonl` are the transcripts of background sub-agents;
  `agent-*.meta.json` holds their spawn metadata.

### Provenance

These traces were copied from the local Claude Code project directory at
`%USERPROFILE%\.claude\projects\c--Users-wushuhong-Desktop-E2E-liter-search\`.
They are preserved here for reproducibility of the research run.
