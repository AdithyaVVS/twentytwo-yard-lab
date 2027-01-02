# V1.1.2 — Live Groq tool calling and intent evaluation

## Checkpoint

- V1.0.0 is live and unchanged (Vercel/Render/Neon).
- Work on `feat/ai-statistical-assistant`. Previous foundation: commit
  `9908669` (83 tests and the fixed-plan demo passed on the owner's laptop).
- This ZIP adds the provider adapter, evaluation corpus and local CLI. The only
  replacement is `requirements-api.txt`, which explicitly declares httpx.
- No API routes, database/schema changes, frontend, production settings,
  deployed model credentials, or hosted resources are added.

## Provider choice and limits

Default `openai/gpt-oss-120b`, optional `openai/gpt-oss-20b`.
Owner's organization screenshot shows 10 RPM, 100 RPD, 8K TPM, 200K TPD per
listed model. Check Billing is Free (not Developer/paid), and verify actual
project limits before using a key; other applications may share the limits.
Use a dedicated key named `the-22-yard-lab`. A separate key is for separation
and revocation, not a separate quota. No trial or paid upgrade is required.

Groq API reference: https://console.groq.com/docs/api-reference
Local tool calling: https://console.groq.com/docs/tool-use/local-tool-calling
Reasoning parameters: https://console.groq.com/docs/reasoning

One chat-completions call requests exactly one of five action-specific tools.
The server attaches the action discriminator based on the tool name; there
is no action argument in the provider tool schema. The tool proposes an action; the server validates it against the existing typed
contract and executes the existing parameterised engine. The provider schema
is non-strict for compatibility; it is NOT the trust boundary. No SQL,
statistics, second model call, built-in web tools, retry, or model fallback.
The response uses the database result and deterministic definitions; any model
prose is ignored. Provider errors are sanitized, and extra/malformed tool
calls are rejected. HTTP timeouts: 5s connect and 20s HTTP operation
(inactivity) timeouts, with a 64 KiB response cap and up to 1000 completion
tokens. These are not an absolute end-to-end latency guarantee.

The question and public dataset catalog are sent to Groq, not rows, private
database credentials or other API secrets. The Groq API key is used solely in
the HTTPS authorization header. Use a dedicated secret and never commit it.

## Local verification (PowerShell, repository root)

After extraction, with the local database running:

```powershell
.\.venv\Scripts\python -m pip install -r requirements.txt
.\.venv\Scripts\python -m pytest
```

The tests use mocked network responses, not actual Groq calls.

Create and copy the new Groq key **after** the script below prompts. It reads
the clipboard without echoing it, runs the evaluation, then restores the prior
environment variable and clears the clipboard. Never paste the key into chat,
source, a URL, or a Git commit.

```powershell
& {
    $previousKey = $env:GROQ_API_KEY
    try {
        Write-Host "Copy the new Groq API key, then return here."
        $null = Read-Host "Press ENTER when ready (do not paste)"
        $key = ([string](Get-Clipboard -Raw)).Trim()
        if ($key -notmatch '^gsk_[A-Za-z0-9_-]+$') {
            throw "No Groq API key detected in clipboard."
        }
        $env:GROQ_API_KEY = $key
        Set-Clipboard -Value ""
        .\.venv\Scripts\python -m scripts.demo_live_assistant --evaluate
    }
    finally {
        if ($null -eq $previousKey) {
            Remove-Item Env:GROQ_API_KEY -ErrorAction SilentlyContinue
        } else {
            $env:GROQ_API_KEY = $previousKey
        }
        Remove-Variable key, previousKey -ErrorAction SilentlyContinue
    }
}
```

Ten questions, one request each and 35s between requests (about 5–7 minutes
depending on provider speed). Stops on provider failure or structural invalid_plan; no automatic retry.
The pace is conservative, not a guarantee against shared organization quotas.
Do not repeatedly run the suite without checking remaining quota.
The report compares expected actions, reasons, exact applied query filters,
minimums, sort direction and resolved player. It is a small development
regression corpus, not an independent representative benchmark.

For a single question while the environment key is set:
```powershell
.\.venv\Scripts\python -m scripts.demo_live_assistant --question "Top 5 IPL wicket takers"
```

To compare the smaller model, specify `--model openai/gpt-oss-20b` explicitly;
do not automatically switch models on quota exhaustion.

## Verification and open work

115 pytest cases passed in the workspace on Python 3.12/PostgreSQL 16.2.
Existing Starlette/httpx deprecation warning persists.

Owner's first live evaluation (original merged tool schema): 4/10 overall;
all five data queries failed structural validation. One diagnostic request
confirmed that Groq had selected the correct nested query but added a
top-level discipline field, which the server correctly rejected as extra.
The corrected provider projects the discriminated union into five narrow
tool schemas instead of merging their properties. It derives the action
from the selected tool name, rejects discriminator overrides and duplicate
JSON keys, and does not remove or coerce invalid arguments. Regression tests
replay the reported failure and confirm the expected corrected tool shape
parses. The unsupported tool prompt also distinguishes other_format from
out_of_scope. Server contracts and SQL engine remain unchanged.

Updated live tool compatibility and semantic accuracy must be verified on
the owner's laptop; no actual new-model inference was executed in the
workspace. Valid-but-wrong plans remain possible. This evaluation is a small
development suite, not a generalization benchmark.

Next: review live failures and extend the evaluation corpus if warranted.
Then add the public endpoint with separately enforced request/token budgets,
disable-on-exhaustion behaviour, safe logging and frontend query preview.
The local script has no persistent daily quota counter; public AI exposure
must wait until appropriate safeguards are implemented. V1.2 research RAG
and vector search remain separate.
