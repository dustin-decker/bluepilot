# bp-dev-models on BluePilot 7.1

This branch used to carry its own driving-model selector (sunnypilot selector v19, the v22 and Chestnut v24 catalogs)
and download hardening. BluePilot 7.1 now ships all of that upstream, so the branch uses upstream's version:

- **Model selection.** `openpilot/sunnypilot/models/fetcher.py` reads the v27 driving-model catalog and the Chestnut
  v28 catalog. The comma 3X and comma four Models pages list every bundle in both, grouped by source. That covers
  every model upstream bp-dev ships.
- **Downloads.** `openpilot/sunnypilot/models/manager.py` downloads in parallel ranged pieces. It resumes from saved
  piece state, retries transient failures with backoff and checks hashes. This replaces the branch's chunk-manifest
  and retry fixes.
- **Cache size** (`openpilot/selfdrive/ui/sunnypilot/model_info.py`) ignores files removed mid-count.
- **The replay prefix cleanup** puts `rm` options first.
- **Downloader progress** is read from stderr (`openpilot/tools/replay/py_tools.cc`).

The branch adds one thing upstream lacks: scrolling labels move at 48 px/s whatever the UI frame rate
(`openpilot/system/ui/widgets/label.py`, from sunnypilot #1967). Before, a label scrolled nine times slower on a
comma 3X running its UI at 20 FPS.

This branch has no lateral (steering) changes. The lateral features of the other BluePilot branches were
re-implemented on 7.1 separately and are not yet vehicle-validated.
