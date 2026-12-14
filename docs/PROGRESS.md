# Progress

## Done

Phase 0 foundation is in the working tree:

- Monorepo layout, `AGENTS.md`, `.cursor/agents/{cv,fullstack,qa}.md`, `.cursor/rules/project.mdc`.
- Docs listed in the project brief.
- `wheat_vision` image loading, EXIF orientation, provisional quality flags, and an analysis result that abstains.
- FastAPI `/health`, `/api/v1/capabilities`, and `POST /api/v1/images/quality`.
- Local image-store implementation, not yet used by a route.
- Fenia landing at `/` and technical approach at `/approach`. `/tech` redirects there. Hosting steps are in `docs/VERCEL.md`. The analysis API is not deployed.
- Pytest, Ruff, ESLint, TypeScript, and `scripts/smoke.sh`.
- GitHub Actions workflow at `.github/workflows/ci.yml`.

No field images have been analyzed. No accuracy number exists. No AWS resource has been created. No model has been trained.

## Test status

Checked on 10 November 2026 (Europe/Bucharest) with `bash scripts/smoke.sh`, then a second `bash scripts/cloud-agent-install.sh`.

- Pytest: 17 passed.
- Ruff check and format: passed.
- Web ESLint, `tsc --noEmit`, and `next build`: passed.
- These tests use synthetic images. They do not validate field measurements.

`npm audit` in `apps/web` reports 8 moderate issues, all from `minimatch` through the TypeScript ESLint tooling that Next.js pins. They are not in the production page runtime. They were left in place rather than forcing a breaking lint upgrade.

## Research 2: test flight (December 2026)

The first flight over the research centre's field was analysed with classical image processing. Scripts and results are in `experiments/2026-12-zbor-test/`. The three Romanian pages are at `/research/2`, behind the research PIN.

- All captures are over one small spot, so no plot-level number exists yet.
- Straight down from about 2 m, the four MS bands align (edge correlation 0.36-0.57). They do not align from an oblique angle or below about 1.5 m.
- Row spacing from a 2D FFT is about 14 cm. It depends on the logged altitude.
- RTK had no corrections, so positions are good to about 1 m. No calibration panel was photographed.
- Next run: exclude weeds by row position, count plants approximately, measure vigour per microplot, compare microplots from video.

## Next

Phase 1 image feasibility, after a real session is placed in `datasets/incoming/<session-id>/` and the remaining answers in `docs/OPEN_QUESTIONS.md` are filled in. Intake, before any measurement, is `scripts/intake_report.py` and `docs/INTAKE.md`. The CV work is specified in `docs/CV_STRATEGY.md`.

## Blockers

- No representative microplot photographs.
- Plot dimensions, border appearance, and growth stage are unknown.
- Project subagents are files on disk. This Cloud Agent's built-in task list does not expose `cv`, `fullstack`, or `qa` as invocable types; Cursor project sessions load `.cursor/agents/`.

## Environment

The linked Cloud Agent environment is personal and dashboard-managed. This session started from the default image. `scripts/cloud-agent-install.sh` was then verified on draft build `bld-20261110-4ab7a151-c120-4b0e-a068-9392e65a44c2` (branch `cursor/phase-0-foundation-ef2d`): a fresh agent on that build imported the packages and passed the same 17 tests. That build cannot be saved as the active environment because it is not from `main`. The install command is proposed for review. It applies to later agents only after it is saved, and a default-branch build can be promoted only once this scaffold is on `main`. There is no per-boot server.
