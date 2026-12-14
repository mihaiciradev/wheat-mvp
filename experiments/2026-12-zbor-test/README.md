# Experiment: test flight, DJI Mavic 3 Multispectral (December 2026)

Programmatic analysis of the test session flown at the research centre: 16 photo captures (11 straight down, 4 oblique, 1 on the ground), 5 videos, and the drone's positioning logs. It runs classical image processing only. No model is trained and no AI is used.

The raw flight (136 files, ~3.6 GB) stays out of Git, as `AGENTS.md` requires.

## Files

| File | What it is |
| --- | --- |
| `analiza.py` | Reads the flight folder and writes `rezultate.json` and `figuri/*.jpg`. It reads XMP metadata, calibrates the MS bands to reflectance, aligns bands (ECC, accepted only if edge correlation improves), and computes NDVI, NDRE, GNDVI and ExG cover. It also measures row spacing (2D FFT on nadir images), compares a height series and simulates higher altitudes. It also checks video camera angles from the vanishing point and decodes the RTCM/RINEX positioning logs. |
| `raport.py` | Builds the self-contained Romanian report `raport.html` from `rezultate.json` and `figuri/`. |
| `rezultate.json` | The numbers behind the published report. |
| `microparcele.py` | Plant clumps per metre of row, crop and weed split by row position, and a top-down ground mosaic from video 0020 with alleys and plot blocks. It writes `microparcele.json` and figures. |
| `raport_microparcele.py` | Builds the short Romanian page `microparcele.html` (research 2.4) from that output. |

The published pages live in `apps/web/research-pages/2/` and are served, behind the research PIN, at `/research/2`.

## Run

Python 3.12 with `numpy` and `opencv-python-headless`.

```bash
python experiments/2026-12-zbor-test/analiza.py <flight-folder> <output-folder>
python experiments/2026-12-zbor-test/raport.py <output-folder>
python experiments/2026-12-zbor-test/microparcele.py <flight-folder> <microplot-output-folder>
python experiments/2026-12-zbor-test/raport_microparcele.py <microplot-output-folder>
```

On Windows, if `-I` hides user-site packages, run with `py -3 -P`. Set `PYTHONIOENCODING=utf-8` so the Romanian text prints.

## Status of the results

- These numbers are not field accuracy. No ground truth was collected.
- All captures are over one small spot, so no plot-level number exists.
- NDVI has a constant offset (bare soil ~0.3), because no calibration panel was photographed.
- Row spacing (~14 cm) depends on the logged altitude, which has an error of several centimetres or more.

## Microplots (research 2.4)

`microparcele.py` makes a first pass on this set:

- It excludes weeds by row position.
- It counts plant clumps along the rows. This is a lower bound on plants.
- It finds plot blocks and alleys in video 0020.
- It checks oblique photos.

What is still open:

- Manual counts in 0.25 m² frames, to calibrate the clump count.
- Weighed samples, to turn green cover into leaf mass.
- The plot plan. The centre says 4 rows per microplot, but the video shows 10 rows between paths.
- Nadir photos at 2.5–3 m over every plot.
