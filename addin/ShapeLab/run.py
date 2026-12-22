"""Fusion 360 add-in entry point for ShapeLab."""
import traceback

import adsk.core


def run(context):
    try:
        # Import as a package when Fusion loads this folder as an add-in.
        from . import ShapeLab
        ShapeLab.run(context)
    except Exception:
        from . import localization
        adsk.core.Application.get().userInterface.messageBox(
            localization.text('ShapeLab could not be started.') + '\n' + traceback.format_exc()
        )


def stop(context):
    try:
        from . import ShapeLab
        ShapeLab.stop(context)
    except Exception:
        adsk.core.Application.get().log('ShapeLab stop failed:\n' + traceback.format_exc())
