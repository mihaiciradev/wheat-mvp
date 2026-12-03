# Phase 1 image intake

This step records what arrived and whether a frame is even a candidate for a later plot check. It does not measure cover, rows, gaps, or plants. It does not treat the public Mavic 3M example as our field data.

Original files stay where they are. The tool only reads them. Review files go under `datasets/derived/intake/`, which Git ignores.

## How to supply a session

One visit is one folder:

```text
datasets/incoming/<session-id>/
  manifest.json
  <original files, unchanged names>
```

`<session-id>` is the visit name you choose, for example `2026-04-12-plot-a`. Put the files from the card in that folder. Do not rename a Mavic 3M group: the color file `*_D.JPG` and the four `*_MS_*.TIF` files share one timestamp. Do not convert them to PNG or strip the metadata.

`datasets/incoming/` and `datasets/derived/` are gitignored. Do not commit the photographs.

Create the manifest after the files are in place:

```bash
python scripts/intake_report.py init datasets/incoming/<session-id>
```

That writes `manifest.json` with an id and a path for each image, and leaves every measurement field null. Fill only the values you actually know. Leave the others null. Then:

```bash
python scripts/intake_report.py report datasets/incoming/<session-id>
```

The report is `datasets/derived/intake/<session-id>/report.md`, with `report.json` and `contact-sheet.jpg` beside it. The contact sheet is a display copy for review. It is not a new original.

## Manifest fields

`version` is 1. `session.id` is the visit name. `session.site` and `session.notes` may be null.

Each image needs `id` and `path`. The path is relative to the session folder and must stay inside it.

These may be null. The report will not invent them:

- `microplot_id`
- `width_m` and `length_m`, the known plot sides in metres
- `gsd_m`, metres per pixel, only when someone measured it
- `growth_stage`
- `border_marking`
- `captured_at`
- `camera_notes`
- `row_count` and `row_spacing_m`, unused until row detection

A colour file is a JPEG, PNG, or similar. A Mavic spectral file is a 16-bit single-band TIFF. The spectral file is a companion of the colour frame from the same shutter. It is not a plot photograph by itself.

## What the report decides

| Label | Meaning |
| --- | --- |
| `plot_candidate` | A stated plot would cover at least 400 pixels on its shorter side, the plot fits in the frame, a microplot id is present, and the colour frame has no quality flag. |
| `plot_review` | The same size test passed, but blur or exposure flags need a person to look. |
| `field_overview` | The stated plot would be under 400 pixels on its shorter side, or the file’s relative altitude is at least 10 m and the plot size cannot be computed. |
| `not_a_plot_photo` | Relative altitude in the file is under 3 m. That is a ground-level frame, such as a calibration panel, not a plot view and not a survey overview. |
| `companion_band` | One spectral band. Keep it with its colour frame. |
| `needs_information` | Plot id, side lengths, or a scale is missing, or the stated size does not fit in the photograph. |
| `unreadable` | The path is missing or the file did not decode. |

The 400-pixel bar and the blur and exposure cutoffs are provisional review rules. They are not a field-validated acceptance test.

Pixels across a plot are `side_m / metres_per_pixel`. The scale is `gsd_m` from the manifest when that number is present. Otherwise, if the file itself contains both a relative altitude and a calibrated focal length in pixels, the report uses `altitude / focal_length` and labels it `nominal_file`. That nominal spacing is not a plot calibration. A focal length in millimetres, on its own, is not enough, and no spacing is estimated from it.

Relative altitude is the height stored in the file, usually above the takeoff point. The report does not correct it to canopy height.

## Still needed from the flight and from the plots

From the person who flies:

- The session folder, with original names and metadata left intact.
- Which shutter groups are the survey, and which are the calibration panel, if a panel was photographed.
- The mission height and overlap they intended, when the file does not already contain a usable altitude.
- For a phone or any camera that does not store altitude and focal length in pixels: a measured metres-per-pixel, or no scale is entered.

From the person who knows the plots, for each plot that appears:

- The microplot id.
- Length and width in metres.
- What marks the edge: board, string, tape, bare soil, paint, or only a change in plants.
- The growth stage in that photograph.

Row count and row spacing can wait. Do not guess them.
