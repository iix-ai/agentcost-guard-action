# AgentCost Guard — AI Secret Leak & Budget CI Gate

Zero-dependency GitHub Action that blocks exposed LLM/cloud API keys (`OpenAI`, `Anthropic`, `GitHub PAT`, `AWS AKIA`, `Stripe/Creem`, `Google AIza`, `PEM`, and non-local DB URIs) in pull requests and models 24-hour autonomous agent runaway spend risk (`GPT-6.3 Astra`, `Claude Opus 4.1`, `Claude Sonnet 4.5`, `Gemini 2.5 Pro`, `DeepSeek V4 Pro`).

## Usage

```yaml
name: AI Agent Security & Cost Gate
on: [push, pull_request]

jobs:
  agentcost-guard:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: iix-ai/agentcost-guard-action@v1
        with:
          path: '.'
          fail-on-secrets: 'true'
          model: 'claude-opus-4-1'
          max-usd-cap: '25'
```

## Runtime Proxy, IDE Extensions & Cloud Plans

- **Local MIT Hard-Cap Proxy & Claude Code Guard**: https://github.com/iix-ai/agentcost-guard
- **Live Burn Simulator & Team Cloud Plans**: https://guard.ii-x.com/?src=gh_action#pricing
- **VS Code Official Marketplace**: https://marketplace.visualstudio.com/items?itemName=IIXLab.agentcost-guard
- **Open VSX (Cursor / Windsurf)**: https://open-vsx.org/extension/iix-ai/agentcost-guard
- **Official MCP Registry Endpoint**: `https://guard.ii-x.com/mcp`

## License

MIT — see [LICENSE](LICENSE).
