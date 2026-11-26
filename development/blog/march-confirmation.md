# How the agent confirms a new march

The squad selection window can close before the game shows what happened to the March command. The agent now tracks the selected squad's portrait and destination line in the march queue. It counts the attack when the same squad has a new outgoing march. A countdown ticking down on an existing march is insufficient evidence. An unconfirmed command is still recorded so the agent avoids immediately retrying the same target. [March queue detection](../../autozombie/hunter.py)

The hunt metric uses this confirmation too. The log records the time from the first visible Returning status to the same squad's next confirmed march. The session summary shows the median of the measured intervals and pending waits. I checked the metric with recordings and automated tests. A live Golden Zombie hunt benchmark is still pending. [Measuring the hunt](../../MY_STYLE.md#measuring-the-hunt)

The agent reads the march time before sending a command. The 9 was unreadable until I found a game screenshot displaying 00:01:49. A template from that frame identified the final digit. Readings from the other 106 saved clocks were identical after the change. [Test results](../log.md#2026-11-26)
