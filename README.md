# ShapeLab

ShapeLab is an Autodesk Fusion add-in that generates organic and mathematical sketch contours.

![screenshot](./files/app_screen.png)


## About ShapeLab

ShapeLab turns adjustable shape parameters into a closed sketch profile in Fusion. It is designed for quickly creating custom outlines that can be used in ordinary sketch, solid, surface, or Form workflows. The generated sketch remains editable in Fusion; the add-in's parameter controls are not retained as a timeline feature.

The tool includes four shape families:

- **Wave** — a repeated wave profile with adjustable count, depth, and two directional diagonal stretches for asymmetric outlines.
- **Squircle** — a superellipse with adjustable squareness, or a rounded rectangle with true circular corner arcs.
- **Pebble** — an irregular organic outline controlled by frequency, depth, and a repeatable random seed.
- **Twisted Star** — a pointed profile with adjustable point count, sharpness, depth, and lateral curvature.

Use **Precision** for a densely sampled fit-point spline and accurate sketch dimensions. For Squircle with Circular Radius corners, Precision creates native circular arcs and straight lines. Use **Sculpt** for a simpler spline with fewer fit points when preparing an outline for a T-Spline workflow. Fit-point count and T-Spline face count are separate: Fusion's Form Extrude still controls the T-Spline topology, and its result may approximate the sketch profile.

ShapeLab supports XY, XZ, and YZ sketch planes, XY dimensions or circumradius sizing, relative or absolute depth, live preview, and local presets. The interface follows Fusion's language preference for German and English, with English as the fallback.

## Download for Fusion

Every push to `main` builds a versioned ZIP and publishes it as a GitHub pre-release. The version comes from `addin/ShapeLab/ShapeLab.manifest`; each commit gets a unique tag such as `v0.1.0-main.a1b2c3d`. Download the ZIP from the repository's **Releases** page, extract it, then add the contained `ShapeLab` folder in Fusion under **Utilities → Add-Ins → Scripts and Add-Ins → Add-Ins → +**.

See the [user guide](docs/user-guide.md) for installation details and the [contribution guide](docs/development.md) for the repository layout and packaging workflow.

## Repository Layout

- `addin/ShapeLab/` — installable Fusion add-in package.
- `docs/` — user and development documentation.
- `tests/` — geometry tests, kept out of the Fusion package.
- `scripts/package_addin.py` — creates a Fusion-ready ZIP containing only the add-in folder.
- `.github/workflows/` — builds and publishes the ZIP as a GitHub Release for pushes to `main`.

## License

ShapeLab is released under the [MIT License](LICENSE).
