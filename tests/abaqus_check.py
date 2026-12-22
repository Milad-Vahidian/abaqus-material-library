"""Checks the whole library inside Abaqus. Run it from the main folder:

    abaqus cae noGUI=tests/abaqus_check.py

It adds every material to a model in every unit system, and then runs one
data check in Abaqus/Standard and one in Abaqus/Explicit, with one element for
each material. The result is written to abaqus_check_report.txt.
"""
import os
import sys

sys.path.insert(0, os.path.join(os.getcwd(), 'MecademyMaterialLibrary'))

from mecamat import library  # noqa: E402

UNITS = library.DEFAULT_UNITS
REPORT = 'abaqus_check_report.txt'


def element_input(solver):
    """Input file with one element for each material (mm, tonne, s, MPa)."""
    explicit = solver == 'explicit'
    nodes, elements, sections, materials, fixed, moved = [], [], [], [], [], []
    for i, m in enumerate(library.load().values(), 1):
        kinds = [b['type'] for b in m['behaviors']]
        shell = 'elastic_lamina' in kinds
        rubber = any(k.startswith('hyperelastic') for k in kinds)
        corners = [(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0)]
        if not shell:
            corners += [(x, y, 1) for x, y, _ in corners]
        ids = [10 * i + k for k in range(len(corners))]
        for n, (x, y, z) in zip(ids, corners):
            nodes.append('%d, %g, %g, %g' % (n, 3. * i + x, y, z))
            (moved if x else fixed).append(n)
        if shell:
            kind = 'S4R'
        elif explicit:
            kind = 'C3D8R'
        else:
            kind = 'C3D8H' if rubber else 'C3D8'
        elements += ['*Element, type=%s, elset=E%d' % (kind, i),
                     ', '.join(str(n) for n in [i] + ids)]
        name = m['abaqus_name']
        if shell:
            sections += ['*Shell Section, elset=E%d, material=%s, '
                         'orientation=Axes' % (i, name), '1., 5']
        else:
            axes = ''
            if 'elastic_engineering_constants' in kinds:
                axes = ', orientation=Axes'
            sections += ['*Solid Section, elset=E%d, material=%s%s'
                         % (i, name, axes), ',']
        # Johnson-Cook damage exists only in Abaqus/Explicit.
        damage = explicit or 'damage_johnson_cook' not in kinds
        card = library.input_card(m, UNITS, damage=damage)
        lines = [x for x in card.splitlines() if not x.startswith('**')]
        if 'density' not in kinds:
            lines += ['*Density', ' 1.e-09,']
        materials += lines
    lines = ['*Heading', 'Mecademy Material Library, data check',
             '*Preprint, model=YES', '*Node, nset=All']
    lines += nodes + elements
    lines += ['*Nset, nset=Fixed'] + ['%d,' % n for n in fixed]
    lines += ['*Nset, nset=Moved'] + ['%d,' % n for n in moved]
    lines += ['*Orientation, name=Axes', '1., 0., 0., 0., 1., 0.', '3, 0.']
    lines += sections + materials
    lines += ['*Initial Conditions, type=TEMPERATURE', 'All, 20.',
              '*Boundary', 'Fixed, ENCASTRE']
    if explicit:
        lines += ['*Step, name=Pull, nlgeom=YES', '*Dynamic, Explicit',
                  ', 1.e-06', '*Boundary, type=VELOCITY', 'Moved, 1, 1, 100.']
    else:
        lines += ['*Step, name=Pull, nlgeom=YES, unsymm=YES', '*Static',
                  '1., 1., 1.e-08, 1.', '*Boundary', 'Moved, 1, 1, 0.0001']
    lines += ['*End Step']
    return '\n'.join(lines) + '\n'


def messages(text):
    """Every different error and warning of a file, with its number."""
    count = {}
    for i, line in enumerate(text):
        if '***ERROR' in line or '***WARNING' in line:
            parts = [line.strip()]
            for following in text[i + 1:i + 8]:
                following = following.strip()
                if not following or following.startswith('*'):
                    break
                parts.append(following)
            message = ' '.join(parts)
            count[message] = count.get(message, 0) + 1
    return ['%d x %s' % (n, message) for message, n in count.items()]


def stability(text):
    """The lines of the data file about the stability of the rubbers."""
    words = ('UNSTABLE', 'STABLE FOR', 'STABILITY')
    result, name = [], None
    for line in text:
        if 'MATERIAL NAME' in line.upper():
            name = line
        elif any(word in line.upper() for word in words) and '***' not in line:
            if name:
                result.append(name)
                name = None
            result.append(line)
    return result


def main():
    import abaqus
    from abaqus import mdb
    from mecamat import kernel
    lines = ['Mecademy Material Library, check inside Abaqus',
             'Abaqus version: %s, Python: %s' % (
                 getattr(abaqus, 'version', '?'), sys.version.split()[0])]

    model, count, errors = mdb.Model(name='MecademyCheck'), 0, 0
    for units in library.UNIT_NAMES:
        for key, data in library.load().items():
            for scale in library.TEMPERATURES:
                try:
                    kernel.addMaterial('MecademyCheck', key, units, scale)
                    count += 1
                except Exception as error:
                    errors += 1
                    lines.append('FAILED %s, %s, %s: %r' % (key, units, scale, error))
    lines.append('Materials created: %d, errors: %d' % (count, errors))
    del model

    for solver in ('standard', 'explicit'):
        name = 'mecamat_' + solver
        with open(name + '.inp', 'w') as handle:
            handle.write(element_input(solver))
        job = mdb.JobFromInputFile(name=name, inputFileName=name + '.inp')
        try:
            job.submit(datacheckJob=True)
            job.waitForCompletion()
        except Exception as error:
            lines.append('%s: %r' % (name, error))
        found, log = [], ['no log file']
        for ending in ('.dat', '.msg', '.sta', '.log'):
            if not os.path.exists(name + ending):
                continue
            with open(name + ending, errors='replace') as handle:
                text = handle.read().splitlines()
            found += [ending + ' ' + line for line in messages(text)]
            if ending == '.dat' and solver == 'standard':
                found += [ending + ' ' + line for line in stability(text)]
            if ending == '.log':
                log = [line for line in text if line.strip()][-1:]
        # Abaqus replaces sum() and other built-in functions in this script.
        failed = [line for line in found if '***ERROR' in line]
        lines.append('Data check %s: %d different error messages, log file: %s'
                     % (solver, len(failed), log[0]))
        lines += found
    with open(REPORT, 'w') as handle:
        handle.write('\n'.join(lines) + '\n')
    sys.__stdout__.write('\n'.join(lines[:60]) + '\nReport: %s\n'
                         % os.path.abspath(REPORT))


if __name__ == '__main__':
    main()
