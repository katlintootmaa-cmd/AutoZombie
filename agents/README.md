# AutoZombie Claude Code agents

This directory contains backup copies of the project agents. Claude Code loads its active agents from `.claude\agents\`.

After editing a backup, copy it into the active directory.

```powershell
Copy-Item .\agents\zombie-*.md .\.claude\agents\ -Force
```

| Agent | Role |
| --- | --- |
| `zombie-architect` | Plans changes without editing files |
| `zombie-developer` | Implements changes with tests first |
| `zombie-tester` | Writes and runs unittest tests |
| `zombie-reviewer` | Reviews changes without editing files |
