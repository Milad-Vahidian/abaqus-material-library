"""Commands of the Mecademy Material Library that run in the Abaqus/CAE kernel.

They can also be used in your own scripts:

    import mecamat.kernel
    mecamat.kernel.addMaterial(modelName='Model-1', materialId='...')
"""
import os

import abaqusConstants
import material  # noqa: F401  (makes the material commands available)
from abaqus import mdb

from mecamat import library


def _constant(value):
    """Turn names such as 'LAMINA' into Abaqus symbolic constants."""
    if isinstance(value, str):
        return getattr(abaqusConstants, value)
    return value


def _find(materialId):
    materials = library.load()
    if materialId not in materials:
        raise ValueError('Select a material first. Unknown material: %r'
                         % materialId)
    return materials[materialId]


def _free_name(model, name):
    """Never overwrite a material that is already in the model."""
    if name not in model.materials.keys():
        return name
    number = 2
    while '%s-%d' % (name, number) in model.materials.keys():
        number += 1
    return '%s-%d' % (name, number)


def addMaterial(modelName, materialId, units=library.DEFAULT_UNITS,
                temperature='Celsius', damage=True, thermal=True):
    """Create a library material in a model and return the Material object."""
    data = _find(materialId)
    if modelName not in mdb.models.keys():
        raise ValueError('The model %r does not exist.' % modelName)
    model = mdb.models[modelName]
    name = _free_name(model, data['abaqus_name'])
    lines = [data['name'], 'Units: %s, %s' % (units, temperature)]
    lines += library.source_lines(data)
    text = '\n'.join(library.ascii_text(line) for line in lines)
    new = model.Material(name=name, description=text)
    try:
        for behavior in library.included(data, units, damage, thermal):
            _create(new, behavior, units, temperature)
    except Exception:
        # Do not leave an incomplete material behind.
        del model.materials[name]
        raise
    print('Mecademy Material Library: "%s" was added to %s.' % (name, modelName))
    print('  Units: %s, temperature in %s' % (units, temperature))
    for line in library.source_lines(data) + library.notes(data, units):
        print('  ' + library.ascii_text(line))
    print('  Check the values against your own data before you use the results.')
    return new


def _create(new, behavior, units, temperature):
    path = library.BEHAVIORS[behavior['type']][1]
    target = new
    for member in path[:-1]:
        target = getattr(target, member)
    arguments = dict(
        (key, _constant(value)) for key, value
        in library.behavior_arguments(behavior, temperature).items())
    table = library.behavior_table(behavior, units, temperature)
    if behavior['type'] == 'inelastic_heat_fraction':
        arguments['fraction'] = table[0][0]
    else:
        arguments['table'] = table
    getattr(target, path[-1])(**arguments)


def writeInputCard(materialId, units=library.DEFAULT_UNITS,
                   temperature='Celsius', damage=True, thermal=True,
                   folder=None):
    """Write the material as an .inp card in the work directory."""
    data = _find(materialId)
    path = os.path.join(folder or os.getcwd(), data['abaqus_name'] + '.inp')
    base, number = path[:-4], 2
    while os.path.exists(path):
        path = '%s-%d.inp' % (base, number)
        number += 1
    with open(path, 'w') as handle:
        handle.write(library.input_card(data, units, temperature,
                                        damage, thermal))
    print('Mecademy Material Library: input card written to ' + path)
    return path


def run(modelName, materialId, units, temperature, damage, thermal, inp):
    """Command of the plug-in window."""
    if inp:
        writeInputCard(materialId, units, temperature, damage, thermal)
    else:
        addMaterial(modelName, materialId, units, temperature, damage, thermal)
