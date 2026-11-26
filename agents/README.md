# AutoZombie Claude Code'i agendid

Selles kaustas on projekti agentide varukoopiad.
Claude Code loeb agente kaustast `.claude\agents\`.

Kui muudad agenti siin, kopeeri see kasutusse:

```powershell
Copy-Item .\agents\zombie-*.md .\.claude\agents\ -Force
```

| Agent | Roll |
| --- | --- |
| `zombie-arhitekt` | Plaanib muudatused, ei muuda faile |
| `zombie-arendaja` | Kirjutab koodi, testid enne |
| `zombie-testija` | Kirjutab ja käivitab unittest-teste |
| `zombie-ulevaataja` | Vaatab muudatused üle, ei muuda faile |
