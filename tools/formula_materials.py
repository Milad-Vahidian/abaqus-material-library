"""Creates the materials that come from published design formulas.

    python tools/formula_materials.py

* Concrete C20/25 to C50/60 for concrete damaged plasticity:
    EN 1992-1-1:2004, Table 3.1 and Eq. (3.14) (compression curve),
    fib Model Code 2010, Sections 5.1.5.2 and 5.1.8.2 (fracture energy and
    bilinear tension softening).
* Hot-rolled structural steel S235 to S460:
    nominal strengths of EN 1993-1-1 and the quad-linear curve of
    Yun and Gardner (2017), doi 10.1016/j.jcsr.2017.01.024.
* S355 at elevated temperature: EN 1993-1-2:2005, Section 3.

Change a grade below, or add one, and run the script again.
"""
import json
import math
import os

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), os.pardir,
                   'MecademyMaterialLibrary', 'mecamat', 'materials')
FORMULA = 'Published formula (facts and numbers, no license needed)'


def r(value, digits=5):
    return float('%.*g' % (digits, value))


def save(folder, material):
    path = os.path.join(OUT, folder)
    os.makedirs(path, exist_ok=True)
    name = os.path.join(path, material['id'] + '.json')
    with open(name, 'w', encoding='utf-8', newline='\n') as handle:
        json.dump(material, handle, indent=1, ensure_ascii=False)
        handle.write('\n')


# --------------------------------------------------------------- concrete

def concrete(fck, cube):
    fcm = fck + 8.0                                   # MPa
    ecm = 22.0e3 * (fcm / 10.0) ** 0.3                # MPa
    fctm = 0.30 * fck ** (2.0 / 3.0)                  # MPa
    ec1 = min(0.7e-3 * fcm ** 0.31, 2.8e-3)
    ecu = 3.5e-3
    k = 1.05 * ecm * ec1 / fcm

    def sigma(strain):
        eta = strain / ec1
        return fcm * (k * eta - eta ** 2) / (1.0 + (k - 2.0) * eta)

    # Compression: elastic up to 0.4 fcm, then the Eurocode curve.
    low, high = 0.0, ec1
    for _ in range(60):
        mid = 0.5 * (low + high)
        low, high = (mid, high) if sigma(mid) < 0.4 * fcm else (low, mid)
    start = low
    strains = [start + (ec1 - start) * i / 8.0 for i in range(9)]
    strains += [ec1 + (ecu - ec1) * i / 5.0 for i in range(1, 6)]
    hardening, damage = [], []
    for strain in strains:
        stress = sigma(strain)
        inelastic = 0.0 if strain == start else strain - stress / ecm
        hardening.append([r(stress * 1e6), r(max(inelastic, 0.0))])
        damage.append([r(1.0 - stress / fcm) if strain > ec1 else 0.0,
                       r(max(inelastic, 0.0))])

    # Tension: bilinear softening with the Model Code fracture energy.
    gf = 73.0 * fcm ** 0.18                           # N/m
    w1, wc = gf / (fctm * 1e6), 5.0 * gf / (fctm * 1e6)
    openings = [0.0, 0.5 * w1, w1, 2 * w1, 3 * w1, 4 * w1]
    ratio = [1.0, 0.6, 0.2, 0.15, 0.10, 0.05]
    # Abaqus needs at least 1 % of the strength at the end of the curve.
    openings.append(w1 + (wc - w1) * 0.945)
    ratio.append(0.011)
    stiffening = [[r(q * fctm * 1e6), r(w)] for q, w in zip(ratio, openings)]
    tension = [[r(0.9 * (1.0 - q)), r(w)] for q, w in zip(ratio, openings)]
    return {
        'id': 'concrete-c%d-%d' % (fck, cube),
        'name': 'Concrete C%d/%d (concrete damaged plasticity)' % (fck, cube),
        'abaqus_name': 'Concrete_C%d_%d' % (fck, cube),
        'category': 'Concrete',
        'model': 'Concrete damaged plasticity (mean strength)',
        'tags': ['concrete', 'cdp', 'beton', 'eurocode 2', 'C%d' % fck],
        'behaviors': [
            {'type': 'density', 'table': [[2400.0]]},
            {'type': 'elastic_isotropic', 'table': [[r(ecm * 1e6), 0.2]]},
            {'type': 'concrete_damaged_plasticity',
             'table': [[30.0, 0.1, 1.16, 0.667, 0.0]]},
            {'type': 'concrete_compression_hardening', 'table': hardening},
            {'type': 'concrete_tension_stiffening', 'table': stiffening},
            {'type': 'concrete_compression_damage', 'table': damage},
            {'type': 'concrete_tension_damage', 'table': tension},
        ],
        'source': {
            'citation': 'EN 1992-1-1:2004, Table 3.1 and Eq. (3.14); fib '
                        'Model Code 2010, Sections 5.1.5.2 and 5.1.8.2',
            'where': 'Calculated by tools/formula_materials.py from '
                     'fck = %d MPa (fcm = %d MPa)' % (fck, fcm),
            'license': FORMULA},
        'notes': [
            'Mean strengths are used (fcm, fctm). They are not design values.',
            'The dilation angle of 30 degrees is a common starting value. '
            'Calibrate it, usually between 30 and 40 degrees.',
            'The viscosity parameter is 0. If an Abaqus/Standard analysis '
            'does not converge, try a small value and check its effect.',
            'Tension softening is given against crack opening, so the results '
            'depend less on the mesh. Use elements with an aspect ratio '
            'close to one.',
            'Damage rule chosen for this library: dc = 1 - stress/fcm after '
            'the peak, dt = 0.9 (1 - stress/fctm).'],
    }


# ------------------------------------------------------- structural steel

def steel(grade, fy, fu, standard):
    modulus, esh = 210.0e3, 0.1 * fy / fu - 0.055
    esh = min(max(esh, 0.015), 0.03)
    eu = max(0.6 * (1.0 - fy / fu), 0.06)
    c1 = (esh + 0.25 * (eu - esh)) / eu
    c2 = (esh + 0.4 * (eu - esh)) / eu
    slope = (fu - fy) / (c2 * eu - esh)
    middle = fy + slope * (c1 * eu - esh)
    points = [(fy / modulus, fy), (esh, fy), (c1 * eu, middle)]
    points += [(c1 * eu + (eu - c1 * eu) * i / 4.0,
                middle + (fu - middle) * i / 4.0) for i in range(1, 5)]
    table = []
    for strain, stress in points:                      # engineering to true
        true = stress * (1.0 + strain)
        plastic = math.log(1.0 + strain) - true / modulus
        table.append([r(true * 1e6), r(plastic) if table else 0.0])
    return {
        'id': 'steel-' + grade.lower(),
        'name': 'Structural steel %s (true stress-strain curve)' % grade,
        'abaqus_name': 'Steel_' + grade,
        'category': 'Steel',
        'model': 'Elastic-plastic, isotropic hardening',
        'tags': ['structural steel', 'eurocode 3', 'hot-rolled', grade],
        'behaviors': [
            {'type': 'density', 'table': [[7850.0]]},
            {'type': 'elastic_isotropic', 'table': [[2.1e11, 0.3]]},
            {'type': 'plastic_isotropic', 'table': table},
            {'type': 'expansion', 'table': [[1.2e-5]]},
        ],
        'source': {
            'citation': 'Yun X, Gardner L. Stress-strain curves for '
                        'hot-rolled steels. Journal of Constructional Steel '
                        'Research 2017, 133, 36-46; strengths from ' + standard,
            'doi': '10.1016/j.jcsr.2017.01.024',
            'where': 'Calculated by tools/formula_materials.py from '
                     'fy = %d MPa and fu = %d MPa' % (fy, fu),
            'license': FORMULA},
        'notes': [
            'Nominal strengths for a thickness up to 40 mm. Real steel is '
            'usually stronger, so use your own test data if you have it.',
            'The curve is already converted to true stress and logarithmic '
            'plastic strain, and it ends at the ultimate strength (necking).'],
    }


def steel_fire():
    temperatures = [20, 100, 200, 300, 400, 500, 600, 700, 800, 900, 1000, 1100]
    ke = [1, 1, .9, .8, .7, .6, .31, .13, .09, .0675, .045, .0225]
    ky = [1, 1, 1, 1, 1, .78, .47, .23, .11, .06, .04, .02]
    kelvin = [t + 273.15 for t in temperatures]

    def conductivity(t):
        return 54.0 - 0.0333 * t if t < 800 else 27.3

    def heat(t):
        if t < 600:
            return 425 + 0.773 * t - 1.69e-3 * t ** 2 + 2.22e-6 * t ** 3
        if t < 735:
            return 666 + 13002.0 / (738 - t)
        if t < 900:
            return 545 + 17820.0 / (t - 731)
        return 650.0

    def elongation(t):
        if t < 750:
            return 1.2e-5 * t + 0.4e-8 * t ** 2 - 2.416e-4
        if t <= 860:
            return 1.1e-2
        return 2e-5 * t - 6.2e-3

    points = [20, 100, 200, 300, 400, 500, 600, 650, 700, 720, 735, 750, 800,
              900, 1200]
    return {
        'id': 'steel-s355-fire',
        'name': 'Structural steel S355 at elevated temperature (20 to 1100 C)',
        'abaqus_name': 'Steel_S355_Fire',
        'category': 'Steel',
        'model': 'Temperature-dependent elastic, perfectly plastic, thermal',
        'tags': ['structural steel', 'fire', 'eurocode 3', 'thermal',
                 'temperature', 'S355'],
        'behaviors': [
            {'type': 'density', 'table': [[7850.0]]},
            {'type': 'elastic_isotropic', 'temperature_dependent': True,
             'table': [[r(2.1e11 * k), 0.3, t] for k, t in zip(ke, kelvin)]},
            {'type': 'plastic_isotropic', 'temperature_dependent': True,
             'table': [[r(355e6 * k), 0.0, t] for k, t in zip(ky, kelvin)]},
            {'type': 'conductivity', 'temperature_dependent': True,
             'table': [[r(conductivity(t)), t + 273.15]
                       for t in [20, 200, 400, 600, 799, 800, 1200]]},
            {'type': 'specific_heat', 'temperature_dependent': True,
             'table': [[r(heat(t)), t + 273.15] for t in points]},
            {'type': 'expansion', 'temperature_dependent': True,
             'zero': 293.15,
             'table': [[r(elongation(t) / (t - 20.0)), t + 273.15]
                       for t in [100, 200, 300, 400, 500, 600, 700, 750, 860,
                                 1000, 1100, 1200]]},
        ],
        'source': {
            'citation': 'EN 1993-1-2:2005, Table 3.1 and Section 3.4.1',
            'where': 'Calculated by tools/formula_materials.py',
            'license': FORMULA},
        'notes': [
            'The yield stress is the effective yield strength of the '
            'Eurocode (stress at 2 % strain) without strain hardening.',
            'Set the initial temperature with a predefined field. Without it '
            'Abaqus starts from 0 degrees.',
            'The Poisson ratio of 0.3 is used at every temperature.'],
    }


if __name__ == '__main__':
    for pair in [(20, 25), (25, 30), (30, 37), (35, 45), (40, 50), (50, 60)]:
        save('concrete', concrete(*pair))
    table = 'EN 1993-1-1:2005, Table 3.1 (EN 10025-2)'
    save('steel', steel('S235', 235, 360, table))
    save('steel', steel('S275', 275, 430, table))
    save('steel', steel('S355', 355, 490, table))
    save('steel', steel('S420N', 420, 520, table.replace('-2)', '-3)')))
    save('steel', steel('S460N', 460, 540, table.replace('-2)', '-3)')))
    save('steel', steel_fire())
