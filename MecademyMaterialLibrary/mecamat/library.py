"""Mecademy Material Library: data access, unit conversion and input file cards.

This module is plain Python. It does not import anything from Abaqus, so it can
be used and tested with any Python 3.10+ interpreter.

Every material is one JSON file in the ``materials`` folder. All values are
stored in SI units (m, kg, s, N, Pa, J, W) with temperatures in kelvin.
"""
import io
import json
import os
import unicodedata

DATA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'materials')

# Factor = size of the SI base unit expressed in the target unit.
# (length, mass, time, temperature interval)
UNIT_SYSTEMS = {
    'SI (m, kg, s, N, Pa)': (1.0, 1.0, 1.0),
    'SI-mm (mm, tonne, s, N, MPa)': (1.0e3, 1.0e-3, 1.0),
    'mm-kg-ms (mm, kg, ms, kN, GPa)': (1.0e3, 1.0, 1.0e3),
    'US-inch (in, lbf*s^2/in, s, lbf, psi)': (
        1.0 / 0.0254, 1.0 / (0.45359237 * 9.80665 / 0.0254), 1.0),
}
UNIT_NAMES = list(UNIT_SYSTEMS)
DEFAULT_UNITS = UNIT_NAMES[1]
TEMPERATURES = ['Celsius', 'Kelvin', 'Fahrenheit']

# Exponents of (length, mass, time, temperature) for every quantity.
DIMENSIONS = {
    '1': (0, 0, 0, 0),
    'length': (1, 0, 0, 0),
    'density': (-3, 1, 0, 0),
    'stress': (-1, 1, -2, 0),
    'compliance': (1, -1, 2, 0),
    'energy_per_area': (0, 1, -2, 0),
    'rate': (0, 0, -1, 0),
    'conductivity': (1, 1, -3, -1),
    'specific_heat': (2, 0, -2, -1),
    'expansion': (0, 0, 0, -1),
}

_JC_DAMAGE = ['1'] * 5 + ['temperature', 'temperature', 'rate']

# behavior type -> (columns, scripting path, scripting arguments, keyword line)
# The scripting path is relative to the Material object. The last item is the
# method to call; the items before it are members created by other behaviors.
BEHAVIORS = {
    'density': (['density'], ['Density'], {}, '*Density'),
    'elastic_isotropic': (['stress', '1'], ['Elastic'], {}, '*Elastic'),
    'elastic_lamina': (
        ['stress', 'stress', '1', 'stress', 'stress', 'stress'],
        ['Elastic'], {'type': 'LAMINA'}, '*Elastic, type=LAMINA'),
    'elastic_engineering_constants': (
        ['stress'] * 3 + ['1'] * 3 + ['stress'] * 3,
        ['Elastic'], {'type': 'ENGINEERING_CONSTANTS'},
        '*Elastic, type=ENGINEERING CONSTANTS'),
    'plastic_isotropic': (['stress', '1'], ['Plastic'], {}, '*Plastic'),
    'plastic_johnson_cook': (
        ['stress', 'stress', '1', '1', 'temperature', 'temperature'],
        ['Plastic'], {'hardening': 'JOHNSON_COOK'},
        '*Plastic, hardening=JOHNSON COOK'),
    'plastic_combined_1': (
        ['stress'] + ['stress', '1'], ['Plastic'],
        {'hardening': 'COMBINED', 'dataType': 'PARAMETERS',
         'numBackstresses': 1},
        '*Plastic, hardening=COMBINED, data type=PARAMETERS, '
        'number backstresses=1'),
    'plastic_combined_2': (
        ['stress'] + ['stress', '1'] * 2, ['Plastic'],
        {'hardening': 'COMBINED', 'dataType': 'PARAMETERS',
         'numBackstresses': 2},
        '*Plastic, hardening=COMBINED, data type=PARAMETERS, '
        'number backstresses=2'),
    'plastic_combined_3': (
        ['stress'] + ['stress', '1'] * 3, ['Plastic'],
        {'hardening': 'COMBINED', 'dataType': 'PARAMETERS',
         'numBackstresses': 3},
        '*Plastic, hardening=COMBINED, data type=PARAMETERS, '
        'number backstresses=3'),
    'cyclic_hardening': (
        ['stress', 'stress', '1'], ['plastic', 'CyclicHardening'],
        {'parameters': 'ON'}, '*Cyclic Hardening, parameters'),
    'rate_johnson_cook': (
        ['1', 'rate'], ['plastic', 'RateDependent'], {'type': 'JOHNSON_COOK'},
        '*Rate Dependent, type=JOHNSON COOK'),
    'damage_johnson_cook': (
        _JC_DAMAGE, ['JohnsonCookDamageInitiation'], {},
        '*Damage Initiation, criterion=JOHNSON COOK'),
    'damage_hashin': (
        ['stress'] * 6, ['HashinDamageInitiation'], {},
        '*Damage Initiation, criterion=HASHIN'),
    'evolution_hashin_energy': (
        ['energy_per_area'] * 4, ['hashinDamageInitiation', 'DamageEvolution'],
        {'type': 'ENERGY'}, '*Damage Evolution, type=ENERGY'),
    'concrete_damaged_plasticity': (
        ['1'] * 5, ['ConcreteDamagedPlasticity'], {},
        '*Concrete Damaged Plasticity'),
    'concrete_compression_hardening': (
        ['stress', '1'],
        ['concreteDamagedPlasticity', 'ConcreteCompressionHardening'], {},
        '*Concrete Compression Hardening'),
    'concrete_tension_stiffening': (
        ['stress', 'length'],
        ['concreteDamagedPlasticity', 'ConcreteTensionStiffening'],
        {'type': 'DISPLACEMENT'},
        '*Concrete Tension Stiffening, type=DISPLACEMENT'),
    'concrete_compression_damage': (
        ['1', '1'],
        ['concreteDamagedPlasticity', 'ConcreteCompressionDamage'], {},
        '*Concrete Compression Damage'),
    'concrete_tension_damage': (
        ['1', 'length'],
        ['concreteDamagedPlasticity', 'ConcreteTensionDamage'],
        {'type': 'DISPLACEMENT'},
        '*Concrete Tension Damage, type=DISPLACEMENT'),
    'hyperelastic_neo_hooke': (
        ['stress', 'compliance'], ['Hyperelastic'],
        {'type': 'NEO_HOOKE', 'testData': 'OFF'}, '*Hyperelastic, neo hooke'),
    'hyperelastic_mooney_rivlin': (
        ['stress', 'stress', 'compliance'], ['Hyperelastic'],
        {'type': 'MOONEY_RIVLIN', 'testData': 'OFF'},
        '*Hyperelastic, mooney-rivlin'),
    'hyperelastic_yeoh': (
        ['stress'] * 3 + ['compliance'] * 3, ['Hyperelastic'],
        {'type': 'YEOH', 'testData': 'OFF'}, '*Hyperelastic, yeoh'),
    'hyperelastic_ogden_1': (
        ['stress', '1', 'compliance'], ['Hyperelastic'],
        {'type': 'OGDEN', 'n': 1, 'testData': 'OFF'},
        '*Hyperelastic, n=1, ogden'),
    'hyperelastic_ogden_2': (
        ['stress', '1'] * 2 + ['compliance'] * 2, ['Hyperelastic'],
        {'type': 'OGDEN', 'n': 2, 'testData': 'OFF'},
        '*Hyperelastic, n=2, ogden'),
    'hyperelastic_ogden_3': (
        ['stress', '1'] * 3 + ['compliance'] * 3, ['Hyperelastic'],
        {'type': 'OGDEN', 'n': 3, 'testData': 'OFF'},
        '*Hyperelastic, n=3, ogden'),
    'mohr_coulomb': (
        ['1', '1'], ['MohrCoulombPlasticity'], {}, '*Mohr Coulomb'),
    'mohr_coulomb_hardening': (
        ['stress', '1'],
        ['mohrCoulombPlasticity', 'MohrCoulombHardening'], {},
        '*Mohr Coulomb Hardening'),
    'conductivity': (['conductivity'], ['Conductivity'], {}, '*Conductivity'),
    'specific_heat': (
        ['specific_heat'], ['SpecificHeat'], {}, '*Specific Heat'),
    'expansion': (['expansion'], ['Expansion'], {}, '*Expansion'),
    'inelastic_heat_fraction': (
        ['1'], ['InelasticHeatFraction'], {}, '*Inelastic Heat Fraction'),
}

DAMAGE = ('damage_johnson_cook', 'damage_hashin', 'evolution_hashin_energy')
THERMAL = ('conductivity', 'specific_heat', 'expansion',
           'inelastic_heat_fraction')


class LibraryError(Exception):
    """A material file or a request is not valid."""


def load(folder=DATA_DIR):
    """Return every material as a dictionary {id: material}."""
    result = {}
    for root, dirs, files in os.walk(folder):
        dirs.sort()
        for name in sorted(files):
            if not name.endswith('.json'):
                continue
            path = os.path.join(root, name)
            with io.open(path, encoding='utf-8') as handle:
                try:
                    material = json.load(handle)
                except ValueError as error:
                    raise LibraryError('%s is not valid JSON: %s' % (path, error))
            if material['id'] in result:
                raise LibraryError('Duplicate material id: ' + material['id'])
            result[material['id']] = material
    return result


def categories(materials):
    return sorted(set(m['category'] for m in materials.values()))


def search(materials, category='', text=''):
    """Return the materials of a category that contain every word of a text."""
    words = text.lower().split()
    found = []
    for material in materials.values():
        if category and material['category'] != category:
            continue
        haystack = ' '.join([
            material['name'], material['id'], material['category'],
            material['model'], ' '.join(material.get('tags', []))]).lower()
        if all(word in haystack for word in words):
            found.append(material)
    return sorted(found, key=lambda m: m['name'].lower())


def convert(value, quantity, units=DEFAULT_UNITS, temperature='Celsius'):
    """Convert one SI value to the selected unit system."""
    if quantity == 'temperature':
        if temperature == 'Kelvin':
            return value
        celsius = value - 273.15
        return celsius * 1.8 + 32.0 if temperature == 'Fahrenheit' else celsius
    length, mass, time = UNIT_SYSTEMS[units]
    degree = 1.8 if temperature == 'Fahrenheit' else 1.0
    result = value
    for factor, power in zip((length, mass, time, degree), DIMENSIONS[quantity]):
        result *= factor ** power
    return result


def clean(value):
    """Remove floating point noise (seven significant digits)."""
    return float('%.7g' % value)


def included(material, units=DEFAULT_UNITS, damage=True, thermal=True):
    """Return the behaviors that are written with the selected options."""
    result = []
    for behavior in material['behaviors']:
        kind = behavior['type']
        if kind in DAMAGE and not damage:
            continue
        if kind in THERMAL and not thermal:
            continue
        if kind == 'concrete_tension_damage' and _is_metre(units):
            continue
        result.append(behavior)
    return result


def _is_metre(units):
    return UNIT_SYSTEMS[units][0] == 1.0


def notes(material, units=DEFAULT_UNITS):
    """Return the notes of a material, with those of the unit system."""
    result = list(material.get('notes', []))
    kinds = [behavior['type'] for behavior in material['behaviors']]
    if 'concrete_tension_damage' in kinds and _is_metre(units):
        result.append(
            'Tension damage is left out in metres. Abaqus computes the '
            'plastic displacement with a specimen length of one length unit, '
            'and one metre gives negative values. Use a millimetre system to '
            'get it.')
    return result


def behavior_arguments(behavior, temperature='Celsius'):
    """Return the scripting arguments of a behavior, without the table."""
    arguments = dict(BEHAVIORS[behavior['type']][2])
    if behavior.get('temperature_dependent'):
        arguments['temperatureDependency'] = 'ON'
    if 'zero' in behavior:
        arguments['zero'] = clean(
            convert(behavior['zero'], 'temperature', DEFAULT_UNITS, temperature))
    return arguments


def behavior_keyword(behavior, temperature='Celsius'):
    """Return the keyword line of a behavior."""
    line = BEHAVIORS[behavior['type']][3]
    if 'zero' in behavior:
        line += ', zero=' + _number(
            behavior_arguments(behavior, temperature)['zero'])
    return line


def behavior_table(behavior, units=DEFAULT_UNITS, temperature='Celsius'):
    """Return the data table of a behavior in the selected units."""
    columns = list(BEHAVIORS[behavior['type']][0])
    if behavior.get('temperature_dependent'):
        columns.append('temperature')
    table = []
    for row in behavior['table']:
        if len(row) != len(columns):
            raise LibraryError('%s needs %d values per row, found %d' % (
                behavior['type'], len(columns), len(row)))
        table.append(tuple(clean(convert(v, q, units, temperature))
                           for v, q in zip(row, columns)))
    return tuple(table)


def source_lines(material):
    source = material['source']
    lines = ['Source: ' + source['citation']]
    if source.get('doi'):
        lines.append('DOI: https://doi.org/' + source['doi'])
    if source.get('where'):
        lines.append('Values from: ' + source['where'])
    lines.append('Source license: ' + source['license'])
    return lines


def _number(value):
    text = '%.7g' % value
    return text if ('.' in text or 'e' in text) else text + '.'


def summary(material, units=DEFAULT_UNITS, temperature='Celsius',
            damage=True, thermal=True):
    """Readable text for the plug-in window."""
    lines = [material['name'], 'Model: ' + material['model'],
             'Units: %s, %s' % (units, temperature), '']
    for behavior in included(material, units, damage, thermal):
        lines.append(behavior_keyword(behavior, temperature).lstrip('*'))
        table = behavior_table(behavior, units, temperature)
        for row in table[:12]:
            lines.append('   ' + ', '.join(_number(v) for v in row))
        if len(table) > 12:
            lines.append('   ... %d more rows' % (len(table) - 12))
    remarks = notes(material, units)
    if remarks:
        lines.append('')
        lines.extend('Note: ' + note for note in remarks)
    lines.append('')
    lines.extend(source_lines(material))
    return '\n'.join(lines)


def input_card(material, units=DEFAULT_UNITS, temperature='Celsius',
               damage=True, thermal=True, name=None):
    """Return the *MATERIAL block for an Abaqus input file."""
    out = ['** ' + material['name'], '** Model: ' + material['model'],
           '** Units: %s, temperature in %s' % (units, temperature)]
    out.extend('** ' + line for line in source_lines(material))
    out.extend('** Note: ' + note for note in notes(material, units))
    out.append('** Mecademy Material Library, https://mecademy.org')
    out = [part for line in out for part in _wrap(ascii_text(line))]
    out.append('*Material, name=' + (name or material['abaqus_name']))
    for behavior in included(material, units, damage, thermal):
        out.append(behavior_keyword(behavior, temperature))
        for row in behavior_table(behavior, units, temperature):
            values = [_number(v) for v in row]
            # An input file data line holds at most eight values.
            for start in range(0, len(values), 8):
                last = start + 8 >= len(values)
                out.append(' ' + ', '.join(values[start:start + 8])
                           + ('' if last else ','))
    return '\n'.join(out) + '\n'


def _wrap(comment, width=100):
    """Split a long comment line of an input file."""
    lines, current = [], '**'
    for word in comment[2:].split():
        if len(current) + len(word) + 1 > width and current.strip('* '):
            lines.append(current)
            current = '**   ' + word
        else:
            current += ' ' + word
    return lines + [current]


_PLAIN = {0x2013: '-', 0x2014: '-', 0x2212: '-', 0x2010: '-', 0x2011: '-',
          0x2018: "'", 0x2019: "'", 0x201c: '"', 0x201d: '"', 0x2026: '...',
          0x00d7: 'x', 0x00b0: ' deg', 0x0142: 'l', 0x0141: 'L', 0x0131: 'i',
          0x00f8: 'o', 0x00d8: 'O', 0x00df: 'ss', 0x03b1: 'alpha',
          0x03b2: 'beta', 0x03b3: 'gamma'}


def ascii_text(text):
    """Abaqus/CAE messages and input files are safest with plain ASCII."""
    text = unicodedata.normalize('NFKD', text.translate(_PLAIN))
    text = ''.join(c for c in text if not unicodedata.combining(c))
    return text.encode('ascii', 'replace').decode('ascii')
