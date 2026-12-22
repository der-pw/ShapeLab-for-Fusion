# Development

## Project Structure

The installable Fusion package lives in `addin/ShapeLab/`. Keep its manifest, `run.py`, Python modules, and `resources/` together: Fusion loads that folder as a Python package, so the relative imports must remain inside it.

Repository documentation lives in `docs/`. Tests and build scripts stay outside the installable folder and are not included in the user ZIP.

## Build the Fusion ZIP Locally

From the repository root, run:

```bash
python scripts/package_addin.py
```

This reads the version from `addin/ShapeLab/ShapeLab.manifest` and creates `dist/ShapeLab_v<version>.zip`. The archive contains a top-level `ShapeLab/` directory, which users select in Fusion after extracting it.

To choose another output path:

```bash
python scripts/package_addin.py path/to/output.zip
```

## GitHub Actions

`.github/workflows/package.yml` runs for each push to `main` and can also be started manually. It publishes the versioned ZIP as a GitHub pre-release asset. Tags use the manifest version plus the short commit hash, for example `v0.1.0-main.a1b2c3d`, so every commit has a unique release even when the manifest version has not changed; the release title nevertheless shows only `ShapeLab v<version>`. Re-running a workflow for the same commit replaces that release's ZIP asset. The ZIP is not uploaded as an Actions artifact or committed to the repository.

## Adding Files

Add runtime files and icons under `addin/ShapeLab/`. Update `scripts/package_addin.py` only if the package gains generated files that should be omitted. Keep documentation, tests, and CI configuration outside `addin/ShapeLab/` so they do not get copied into user downloads.
