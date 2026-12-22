# Changelog

## 1.0.0 (2026-12-22)

First public version, tested in Abaqus 2024.

- The note of the unaged EPDM rubber gives the stability limit that Abaqus reports

## 0.1.2 (2026-12-22)

- The list and the text area follow the size of the window, long lines are wrapped
- `tests/abaqus_check.py` no longer stops because Abaqus replaces the function `sum`

## 0.1.1 (2026-12-22)

After the first check in Abaqus 2024 (816 materials created, no errors):

- Concrete: the tension softening curve now ends just above the minimum stress of Abaqus
- New notes about zero dilation angles and the compressibility of rubber in Abaqus/Explicit
- `tests/abaqus_check.py` counts equal warnings and lists the stability of the rubber materials
- Installation in the central plug-in folder

## 0.1.0 (2026-12-22)

First test version.

- Abaqus/CAE plug-in for Abaqus 2024 and newer
- 68 materials in nine categories
- Four unit systems, three temperature scales
- Ready input file cards
