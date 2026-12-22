# Contributing

Corrections and new materials are welcome. A correction of a wrong number is the most useful contribution.

## Rules for the data

1. **Every material needs a source that others can open**: an open-access paper, a public standard value, a published formula, or your own test data with a short description.
2. **Do not copy from commercial databases or websites** such as MatWeb, Granta or paid Abaqus libraries. Their terms do not allow it.
3. **Do not guess.** If a value is missing in the source, leave it out, or write the assumption in `notes`.
4. **Write down every change** you make to a printed value, for example a corrected unit.
5. Use the license of the source in `source.license`: `CC BY 4.0`, `CC BY`, `CC0`, `Published formula ...` or `Own test data`.

## Add a material

1. Copy a similar file in `MecademyMaterialLibrary/mecamat/materials/<category>/`.
2. Give it a new `id`. The file name is the `id` plus `.json`. Use lower case letters, numbers and hyphens.
3. Choose a new `abaqus_name`: start with a letter, use letters, numbers and underscores, at most 38 characters.
4. Enter the values in **SI units with temperatures in kelvin**. Plastic strain, stress and strain must be true (logarithmic) values.
5. Run:

```
python tools/write_cards.py
python -m unittest discover -s tests
```

6. Open a pull request and add a link to the source. If you do not use Git, open an issue with the values and the source.

The categories are Steel, Aluminum, Other metals, Concrete, Composites, Rubber, Polymers, Wood, and Soil and rock.

## Behavior types

The columns are in the same order as in Abaqus.

| Type | Columns | SI units |
| --- | --- | --- |
| `density` | ρ | kg/m³ |
| `elastic_isotropic` | E, ν | Pa, - |
| `elastic_lamina` | E1, E2, ν12, G12, G13, G23 | Pa, Pa, -, Pa, Pa, Pa |
| `elastic_engineering_constants` | E1, E2, E3, ν12, ν13, ν23, G12, G13, G23 | Pa, Pa, Pa, -, -, -, Pa, Pa, Pa |
| `plastic_isotropic` | true yield stress, plastic strain | Pa, - |
| `plastic_johnson_cook` | A, B, n, m, T melt, T transition | Pa, Pa, -, -, K, K |
| `plastic_combined_1` | σ0, C1, γ1 | Pa, Pa, - |
| `plastic_combined_2` | σ0, C1, γ1, C2, γ2 | Pa, Pa, -, Pa, - |
| `plastic_combined_3` | σ0, C1, γ1, C2, γ2, C3, γ3 | Pa, Pa, -, Pa, -, Pa, - |
| `cyclic_hardening` | σ0, Q∞, b | Pa, Pa, - |
| `rate_johnson_cook` | C, reference strain rate | -, 1/s |
| `damage_johnson_cook` | d1, d2, d3, d4, d5, T melt, T transition, reference strain rate | -, -, -, -, -, K, K, 1/s |
| `damage_hashin` | XT, XC, YT, YC, SL, ST | Pa |
| `evolution_hashin_energy` | G fiber tension, G fiber compression, G matrix tension, G matrix compression | J/m² |
| `concrete_damaged_plasticity` | dilation angle (degrees), eccentricity, fb0/fc0, K, viscosity parameter | - |
| `concrete_compression_hardening` | stress, inelastic strain | Pa, - |
| `concrete_tension_stiffening` | stress, cracking displacement | Pa, m |
| `concrete_compression_damage` | dc, inelastic strain | - |
| `concrete_tension_damage` | dt, cracking displacement | -, m |
| `hyperelastic_neo_hooke` | C10, D1 | Pa, 1/Pa |
| `hyperelastic_mooney_rivlin` | C10, C01, D1 | Pa, Pa, 1/Pa |
| `hyperelastic_yeoh` | C10, C20, C30, D1, D2, D3 | Pa, Pa, Pa, 1/Pa, 1/Pa, 1/Pa |
| `hyperelastic_ogden_1` | μ1, α1, D1 | Pa, -, 1/Pa |
| `hyperelastic_ogden_2` | μ1, α1, μ2, α2, D1, D2 | Pa, -, Pa, -, 1/Pa, 1/Pa |
| `hyperelastic_ogden_3` | μ1, α1, μ2, α2, μ3, α3, D1, D2, D3 | Pa, -, Pa, -, Pa, -, 1/Pa, 1/Pa, 1/Pa |
| `mohr_coulomb` | friction angle, dilation angle (degrees) | - |
| `mohr_coulomb_hardening` | cohesion, plastic strain | Pa, - |
| `conductivity` | λ | W/(m K) |
| `specific_heat` | c | J/(kg K) |
| `expansion` | α | 1/K |
| `inelastic_heat_fraction` | fraction | - |

Special rules:

- `"temperature_dependent": true` adds one column at the end of each row: the temperature in kelvin.
- `"zero": 293.15` in an `expansion` behavior sets the reference temperature of a temperature-dependent expansion coefficient.
- `d3` of the Johnson-Cook damage model uses the sign of Abaqus: exp(-d3 × triaxiality).
- For Ogden, Abaqus uses 2μ/α² in front of each term. Many papers use μ/α. Then store μ × α / 2.
- Order matters: `rate_johnson_cook` and `cyclic_hardening` come after the plastic behavior, `evolution_hashin_energy` after `damage_hashin`, the concrete tables after `concrete_damaged_plasticity`, and `mohr_coulomb_hardening` after `mohr_coulomb`.

## Add a new behavior type

Add one entry to `BEHAVIORS` in `MecademyMaterialLibrary/mecamat/library.py`:

```python
'conductivity': (
    ['conductivity'],        # quantity of each column, used for the units
    ['Conductivity'],        # path to the scripting command of the material
    {},                      # extra arguments of the scripting command
    '*Conductivity'),        # keyword line of the input file
```

If the quantity is new, add its exponents of length, mass, time and temperature to `DIMENSIONS`. The window, the kernel command, the unit conversion and the input cards then work without other changes. Damage and thermal types also go into `DAMAGE` or `THERMAL`, so that the check boxes find them.

## Add a unit system

Add one line to `UNIT_SYSTEMS` in the same file: the size of one metre, one kilogram and one second in your units. Add a folder name for it in `tools/write_cards.py`.

## Code

The plug-in uses only the Python standard library and must run with Python 3.10. Files inside `MecademyMaterialLibrary` with the ending `.py` use plain ASCII.
