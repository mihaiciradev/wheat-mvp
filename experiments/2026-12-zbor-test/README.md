# Experiment: test flight, DJI Mavic 3 Multispectral (December 2026)

Programmatic analysis of the test session flown at the research centre: 16 photo captures (11 straight down, 4 oblique, 1 on the ground), 5 videos, and the drone's positioning logs. It runs classical image processing only. No model is trained and no AI is used.

The raw flight (136 files, ~3.6 GB) stays out of Git, as `AGENTS.md` requires.

## Files

| File | What it is |
| --- | --- |
| `analiza.py` | Reads the flight folder and writes `rezultate.json` and `figuri/*.jpg`. It reads XMP metadata, calibrates the MS bands to reflectance, aligns bands (ECC, accepted only if edge correlation improves), and computes NDVI, NDRE, GNDVI and ExG cover. It also measures row spacing (2D FFT on nadir images), compares a height series and simulates higher altitudes. It also checks video camera angles from the vanishing point and decodes the RTCM/RINEX positioning logs. |
| `raport.py` | Builds the self-contained Romanian report `raport.html` from `rezultate.json` and `figuri/`. |
| `rezultate.json` | The numbers behind the published report. |

The three published pages live in `apps/web/research-pages/2/` and are served, behind the research PIN, at `/research/2`.

## Run

Python 3.12 with `numpy` and `opencv-python-headless`.

```bash
python experiments/2026-12-zbor-test/analiza.py <flight-folder> <output-folder>
python experiments/2026-12-zbor-test/raport.py <output-folder>
```

On Windows, if `-I` hides user-site packages, run with `py -3 -P`. Set `PYTHONIOENCODING=utf-8` so the Romanian text prints.

## Status of the results

- These numbers are not field accuracy. No ground truth was collected.
- All captures are over one small spot, so no plot-level number exists.
- NDVI has a constant offset (bare soil ~0.3), because no calibration panel was photographed.
- Row spacing (~14 cm) depends on the logged altitude, which has an error of several centimetres or more.

## Next run

Do these on the next data, not on this set:

- Exclude weeds by row position: green on the row line is crop, green between rows is weed.
- Count wheat plants approximately.
- Measure vigour per microplot.
- Compare microplots from a video.
- Check what oblique photos still give.
