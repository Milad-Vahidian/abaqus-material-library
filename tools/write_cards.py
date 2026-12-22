"""Writes the ready input file cards and the material table of the README.

    python tools/write_cards.py

Run it after every change in the materials folder.
"""
import os
import re
import shutil
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'MecademyMaterialLibrary'))

from mecamat import library  # noqa: E402

FOLDERS = dict(zip(library.UNIT_NAMES,
                   ['SI_m_Pa', 'SI_mm_MPa', 'mm_kg_ms_GPa', 'US_inch_psi']))


def cards():
    """Return {relative path: text} for every material and unit system."""
    result = {}
    for material in library.load().values():
        for units, folder in FOLDERS.items():
            path = '%s/%s/%s.inp' % (
                folder, material['category'].replace(' ', '_'),
                material['abaqus_name'])
            result[path] = library.input_card(material, units)
    return result


def table():
    """Return the list of materials as a Markdown table."""
    materials = library.load()
    lines = ['| Category | Material | Model | Source |',
             '| --- | --- | --- | --- |']
    for category in library.categories(materials):
        for m in library.search(materials, category):
            source = m['source']
            first = source['citation'].split('. ')[0].split(',')[0]
            if source.get('doi'):
                year = (re.search(r' (20\d\d), \d', source['citation'])
                        or re.search(r'\b((?:19|20)\d\d)\b', source['citation']))
                if year:
                    first += ', ' + year.group(1)
                text = '[%s](https://doi.org/%s)' % (first, source['doi'])
            else:
                text = 'EN 1992-1-1, fib Model Code 2010' if (
                    category == 'Concrete') else first
            lines.append('| %s | %s | %s | %s |' % (
                category, m['name'], m['model'], text))
    return '\n'.join(lines)


def main():
    folder = os.path.join(ROOT, 'inp_cards')
    if os.path.isdir(folder):
        shutil.rmtree(folder)
    for path, text in cards().items():
        path = os.path.join(folder, *path.split('/'))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, 'w', encoding='ascii', newline='\n') as handle:
            handle.write(text)
    text = _read('README.md')
    start, end = '<!-- materials -->', '<!-- /materials -->'
    before, after = text.split(start)[0], text.split(end)[1]
    _write('README.md', before + start + '\n' + table() + '\n' + end + after)


def _read(name):
    with open(os.path.join(ROOT, name), encoding='utf-8') as handle:
        return handle.read()


def _write(name, text):
    text = re.sub(r'\b\d+ materials\b', '%d materials' % len(library.load()), text)
    with open(os.path.join(ROOT, name), 'w', encoding='utf-8',
              newline='\n') as handle:
        handle.write(text)


if __name__ == '__main__':
    main()
