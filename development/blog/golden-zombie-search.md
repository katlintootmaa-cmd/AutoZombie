# Finding Golden Zombies along the return route

When the agent kept moving forward to find new targets, it left the next zombies far from returning squads. Now the first two distinct squads dispatched in a session become the primary pair. As one starts returning, the agent centers the map on it and checks the entire visible area. If needed, it checks up to eight overlapping neighboring views. After dispatching the next march, it keeps looking in the same area. [Hunt workflow](../../MY_STYLE.md)

The earlier check could mistake a gold mine's graphics and level 10 badge for a zombie. The agent now checks for the zombie's face and helmet above the badge at several sizes. When it skips a candidate, it can save a small map crop in the diagnostics. The crop lets me check whether a march line really pointed to the zombie, for example. [Hunt metrics and diagnostics](../../MY_STYLE.md#measuring-the-hunt)
