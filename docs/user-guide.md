# ShapeLab 0.1.0 – Autodesk Fusion

A modular, standalone sketch contour generator for Windows and macOS. No external Python packages or internet connection are required.

## Installation

1. Extract the ZIP. The `ShapeLab` folder must directly contain `run.py`, `ShapeLab.py`, `ShapeLab.manifest`, `geometry.py`, `persistence.py`, and `updates.py`.
2. In Fusion, open **Utilities → Add-Ins → Scripts and Add-Ins → Add-Ins**.
3. Click **+** and select the extracted `ShapeLab` folder containing `run.py` and `ShapeLab.manifest`.
4. Select ShapeLab and click **Run**. Optionally enable **Run on Startup**.
5. In **Design → Solid → Create**, the **ShapeLab** command appears. The older WaveContour add-in can remain installed.

## Language

ShapeLab follows Fusion's **User Language** preference. German Fusion uses the German interface; all other languages fall back to English. Restart Fusion after changing its language preference, as Fusion applies that setting at startup.

## Usage

- Choose **Wave**, **Squircle**, **Pebble**, or **Twisted Star**.
- **XY** sizing sets the target outer dimensions in local sketch coordinates. **Radius** sets the maximum distance from the sketch origin (circumradius), not the corner radius.
- Shape depth can be relative (percent) or absolute (mm). Switching units converts the current value. For Wave and Star, depth is peak-to-valley. For Pebble, it is the radial variation. In XY mode, absolute radial depth uses the smaller affine scale, so individual peaks can have different actual depths when the target dimensions are not proportional.
- Rotation is applied before XY normalization, preserving the target outer dimensions after rotation. For Circular Radius corners, ShapeLab sets rotation to 0° because that contour type requires it.
- **Sketch Plane** lists XY / XZ / YZ and the active component's existing construction planes. The selected plane is used for both live preview and the created sketch. Presets retain a construction plane by its Fusion entity token; if that plane is deleted, loading the preset selects XY.
- Live preview displays a temporary native sketch profile. **OK** creates the final sketch; **Cancel** leaves no intended model change.
- The finished sketch is independent of the add-in and can be edited normally in Fusion. ShapeLab parameters are not retained in the timeline.

## Shape Families

| Shape | Parameters |
| --- | --- |
| Wave | Wave count, depth, two diagonal asymmetry sliders |
| Squircle | Superellipse (exponent 2 is an ellipse; higher values are more rectangular) or Circular Radius corners |
| Pebble | Irregularity (frequencies), depth, reproducible random seed |
| Twisted Star | Point count, depth, sharpness, lateral curvature |

For **Squircle / Circular Radius**, Precision creates true circular arcs and straight edges. Relative corner radius is a percentage of half the shorter side; absolute radius is in mm. Circular Radius currently uses XY dimensions and 0° rotation. In Sculpt, the same outline is approximated by a simplified spline, so the corner radius is not exact.

### Wave Asymmetry

Wave has two signed integer diagonal sliders, each ranging from −100% to +100% in whole percentage steps with a neutral center at 0:

- **↗ / ↙:** positive stretches toward the top right; negative toward the bottom left.
- **↖ / ↘:** positive stretches toward the top left; negative toward the bottom right.

The stretch blends smoothly into the contour and acts before rotation. Both sliders at 0 reproduce the original Wave. XY sizing still sets the final outer width and height; Radius sizing still sets the circumradius. The percentages describe the local radial stretch before sizing, not a displacement in millimeters. Depth controls the underlying waves; the stretch also changes their local depth. Saved presets include both values, and older presets start with neutral asymmetry.

Slider spin steps are explicit: 0.1 for all floating-point sliders; 1 for asymmetry and other integer controls. These use Fusion's native `spinStep` property for the spin buttons; the API does not document a separate mouse-wheel step setting. Asymmetry values from older presets are rounded to whole percentages when loaded.

## Output Modes

**Precision:** a periodic native fit-point spline (or circular arcs and lines for Circular Radius). Uses 16–48 fit points per symmetry section, 32 by default. The analytic contour is sampled densely and normalized to the target dimensions. Fusion must detect exactly one profile. The resulting spline is measured through Fusion's curve evaluator with a 0.001 mm chord tolerance. If measured outer-dimension error exceeds 0.05 mm, creation is rejected; increase precision or choose a less extreme shape. This threshold is a check target, not a guaranteed drawing tolerance or calibrated measurement. Absolute depth of an interpolated spline is approximate.

**Sculpt:** a periodic fit-point spline with 4–16 fit points per symmetry section. For example, five waves use 20, 40, or 60 points (4, 8, or 12 per wave). Fewer fit points increase deviation from the mathematical target profile. In Fusion's Form workspace, choose the T-Spline face count separately during Form Extrude (for example, 20 or 40 for five waves) to get suitable topology. ShapeLab 0.1 does not create T-Spline faces; fit points are not automatically T-Spline control points.

## Presets

The last confirmed settings are stored locally in `~/.shapelab/settings.json`. Enable **Save as Preset** and enter a name; the preset is saved when you click **OK**. Existing names are not overwritten. Select a saved preset under **Load Preset** to load it. To remove one, select it there, click **Delete Preset…**, and confirm the prompt. After a successful check, the dialog rechecks GitHub for the newest ShapeLab release at most once a day and shows an update notice in the footer if a newer build exists (the always-visible project link leads to the releases there). Nothing is downloaded or installed automatically, and failed checks (e.g. offline) are retried the next time the dialog opens. No project data or presets are transmitted.

## Development Checks

- Python tests cover shape families, proportional scaling, switching without jumps, absolute depth, circumradius, Sculpt resolution, seed, true corner radius, diagonal asymmetry, invalid values, and serialization.
- Run tests from the repository root with `python -m unittest discover -s tests -v`.
- Fusion itself is not available in the development environment. Installation, live preview, native profile validation, extrusion, and Form Extrude have not been run inside Fusion here.

## Suggested Manual Checks

1. Wave: 118 × 106 mm, five waves, 20% depth, Precision. Click OK and extrude the profile normally.
2. Wave: same settings in Sculpt, with 4 / 8 / 12 points per section. Try Form Extrude with 20 / 40 / 60 faces and twist the top; compare the visual deviation.
3. Double the size at relative depth, then switch from relative to absolute, change size, and check that absolute depth is preserved.
4. Create a Squircle with a 12 mm Circular Radius corner in Precision and measure the arc radius.
5. Check Pebble with matching and different seeds. Test Twisted Star with positive and negative curvature. Save a preset, reopen the add-in, and load it.
6. Cancel while live preview is active and check that no extra sketch remains.
7. Wave: vary each diagonal slider in both directions, then combine them. Verify neutral values, rotation, XY dimensions, Radius sizing, Precision and Sculpt, preset save/load, and switching to another family.
8. Use the mouse wheel and spin buttons on float and integer sliders. Check the fine steps above, including near 0 and at the limits.
