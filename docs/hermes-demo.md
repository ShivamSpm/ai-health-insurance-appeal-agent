# Hermes Agent demo

The same `skills/` folder and the same case tools, run by a second agent runtime: [Hermes Agent](https://hermes-agent.nousresearch.com/) (Nous Research) on Crusoe. Hermes loads skills in the agentskills.io `SKILL.md` format natively.

## How it fits together

```
Hermes Agent (its own loop and prompts, DeepSeek V4 Pro on Crusoe)
  ├── skills: external_dirs → this repo's skills/      (the same files our agent loads)
  └── MCP (stdio) → `appeal-agent mcp case-031`
                     └── CaseSession: the same tools, validation, citation checks and self-check
                         └── each session is stored as a run, "hermes/<model>"
                             → trace view, `appeal-agent score-run <run_id>`
```

The MCP server exposes our tools except `load_skill` and `read_skill_file`, because Hermes loads skills its own way. Tool schemas come from `TOOL_SPECS`, so they can't drift from our agent's. Held-out cases are refused.

Hermes makes the LLM calls itself, so a Hermes run records tool calls, findings and the letter, but not tokens, cost or which skills were loaded. `score-run` shows those metrics as "n/a".

## Setup (Windows, native, no WSL)

1. **Install Hermes.** Run this yourself in PowerShell; it's Nous Research's installer:
   ```powershell
   iex (irm https://raw.githubusercontent.com/NousResearch/hermes-agent/main/scripts/install.ps1)
   ```
   Open a new terminal, then check with `hermes --version`. Hermes lives in `%LOCALAPPDATA%\hermes\`.

2. **Add the API key.** Put a `CRUSOE_API_KEY=...` line in `%LOCALAPPDATA%\hermes\.env`. This is Hermes's own `.env`, not the repo's.

3. **Configure.** Merge this into `%LOCALAPPDATA%\hermes\config.yaml`:
   ```yaml
   model:
     provider: custom
     base_url: https://api.inference.crusoecloud.com/v1/
     default: deepseek-ai/DeepSeek-V4-Pro
     api_key: ${CRUSOE_API_KEY}

   model_overrides:            # Crusoe rejects the "developer" role
     custom:
       deepseek-ai/DeepSeek-V4-Pro:
         system_role: system

   skills:
     external_dirs:
       - G:/Projects/AI-Health-Insurance-Appeal-Agent/skills

   mcp_servers:
     appeal:
       command: C:/Users/<you>/.local/bin/uv.exe
       args: [run, --directory, G:/Projects/AI-Health-Insurance-Appeal-Agent/backend,
              appeal-agent, mcp, case-031]
   ```

4. **Lock down the tools.** Run `hermes tools` and disable everything except skills and MCP: terminal, web, browser, file editing and memory. Hermes then can't run shell commands or edit files, only load skills and call our tools.

## Running the demo

```powershell
hermes
```
In the chat, enter:
```
Please analyze case case-031 and prepare the member's appeal.
```
This is the same task prompt our agent gets. Screen-record the session.

Afterwards:
- `git status skills/` should show no changes. Hermes can edit external skill folders; revert anything it touched.
- `uv run appeal-agent runs`: the newest `hermes/...` run.
- `uv run appeal-agent score-run <run_id>`: the same metrics as our evals.
- `uv run appeal-agent serve`, then the case-031 workspace in the UI shows the Hermes run next to the native ones.

## Status

**Deferred.** The MCP server is built and tested (`backend/tests/test_mcp_server.py`, including a real stdio session). The Hermes install, the demo run and the recording come after the core project is finished. Two config details are unverified against a running Hermes: the `model_overrides` system-role key, and whether `${CRUSOE_API_KEY}` is read from Hermes's `.env`.
