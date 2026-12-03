# Datasets

Raw field photographs are not stored in Git.

Place one visit in `datasets/incoming/<session-id>/` (gitignored). Keep the original filenames and metadata. Describe the visit with `manifest.json`, copied from `manifest.example.json` or created with `python scripts/intake_report.py init`. The intake rules are in `docs/INTAKE.md`.

`datasets/raw/` and `datasets/derived/` are reserved for originals and generated masks or overlays. Both are gitignored.

Twenty to thirty photographs are a technical feasibility set, not a production training set. See `docs/DATA_STRATEGY.md` for the manifest fields and the separation between predictions, corrections, and ground truth.
