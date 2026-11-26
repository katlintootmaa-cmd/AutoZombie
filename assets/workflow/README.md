# Workflow detection templates

These crops come from the user's existing templates and screenshots. The originals remain in `assets/templates/`. The `manifest.json` file records all crops, sources, search regions and thresholds.

The workflow supports 720 × 1280 screenshots at the sampled layout and zoom. Search regions restrict matching to the relevant controls. The four squad locations are defined in `workflow.py`.

The 0.88 threshold for the idle icon came from manually reviewed samples. Grayscale matches across squads scored roughly 0.89–1.00. These initial samples overlap the development set. Use fresh frames to assess reliability after game updates or under different conditions.

The `goldie` and `goldie_1` templates are copies of existing candidates. Verify target type and level separately. Battle results and squad readiness require evidence beyond gift icons or squad portraits.

The workflow is a dry run. Detection cannot authorize purchases or attacks.

The overview map uses `overview_goldie`, derived from the user's `map_goldie` template. The crop excludes the level number. Shape and orange color checks distinguish these candidates from red skulls. A marker for the home button at the bottom of the screen identifies the overview map. A new source image contained four fully visible candidates, all detected. The check skips icons clipped by the edge or hidden by UI. Read the level separately.
