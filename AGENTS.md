# AutoZombie development instructions

- Before making changes, read the project overview and the hunt workflow. [README](README.md) · [MyStyle](MY_STYLE.md)
- Update the development log after every substantial development step, decision or check, including when the user does not explicitly request it. Under the date in Estonia (`YYYY-MM-DD`), record the work, affected files or functions, and the actual results of checks. Note significant unfinished work and blockers. Add work to the existing section for that day and keep earlier entries. [Development log](development/log.md)
- In the log, distinguish automated tests, checks on recorded game screenshots and live-game trials.
- Write a longer blog post when a development milestone forms a complete story. Explain the problem, the chosen solution and the outcome. Add the post to the blog index. [Development blog](development/blog/README.md)

## GitHub workflow

- These rules apply to every agent in this repository. Before starting, search open and closed GitHub issues by feature, symptom, and exact error text. Reuse a matching issue. Link the previous issue if a bug has returned.
- If there is no match, open an issue explaining the need and include a checklist of observable acceptance criteria. Write every issue title in the Connextra format `As a <role>, I want <change>, so that <benefit>`.
- Label bug reports `bug` and include steps to reproduce, expected and actual behavior, exact error text when available, and the relevant OS, Python, emulator, or tool versions. Include an acceptance criterion that verifies the fix using the reproduction steps.
- Use a separate branch for each issue, such as `feature/42-session-summary` or `fix/42-startup-error`, and reference the issue number in the commit. Verify the acceptance criteria before asking the maintainer for approval.
- After the maintainer approves, update `main`, squash-merge the branch as one commit, and push `main` to `origin`.

- After confirming that the squash commit is on the remote default branch, automatically close the linked issue if it is still open (`gh issue close <number>`). Include the squash commit in the closing comment.
- Automatically delete the merged feature branch locally (`git branch -D <branch>`) and on `origin` wherever it exists (`git push origin --delete <branch>`). Before deletion, verify that the branch contains only the work included in the merge and that no worktree has it checked out. The maintainer has authorized the issue closure and branch cleanup in advance, so do them without asking.
