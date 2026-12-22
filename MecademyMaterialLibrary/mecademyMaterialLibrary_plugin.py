"""Registers the Mecademy Material Library in the Plug-ins menu.

Copy the whole MecademyMaterialLibrary folder to the abaqus_plugins folder in
your home directory and restart Abaqus/CAE.
"""
import os
import sys

from abaqusGui import getAFXApp

_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.append(_HERE)

from mecamat import __version__  # noqa: E402
from mecamat.dialog import MaterialForm  # noqa: E402

toolset = getAFXApp().getAFXMainWindow().getPluginToolset()
toolset.registerGuiMenuButton(
    buttonText='Mecademy|Material Library...',
    object=MaterialForm(toolset),
    kernelInitString='import mecamat.kernel',
    version=__version__,
    author='Mecademy',
    description='Adds materials with documented sources to your model, '
                'in the unit system you choose.',
    helpUrl='https://mecademy.org')
