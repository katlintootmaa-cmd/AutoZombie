# Running BlueStacks in the background

The first AutoZombie version brought the BlueStacks window to the foreground to click. That got in the way when I wanted to work in another Windows app. I could already capture the game screen from Android, so I moved taps, drags, zoom and the Back button to Android over ADB as well. Select this mode with the `--background` flag. [Running in background mode](../../docs/agent.md#background-mode)

During a longer rally session, a screenshot read went unanswered for 15 seconds and ended the session. I added recovery attempts that verify the same device, the frame dimensions and that Last War is active. A later session had three timeouts of the same kind and recovered on the first retry each time. [Recovery results](../log.md#2026-11-26)
