"""Tests that run without Abaqus:  python -m unittest discover -s tests

They check the data files, the unit conversion, the input file cards, and the
kernel command and the window against simple stand-ins for the Abaqus modules.
"""
import ast
import math
import os
import re
import sys
import tempfile
import types
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PLUGIN = os.path.join(ROOT, 'MecademyMaterialLibrary')
sys.path.insert(0, PLUGIN)

from mecamat import library  # noqa: E402

MATERIALS = library.load()
SI, SI_MM, KG_MS, INCH = library.UNIT_NAMES
CATEGORIES = {'Steel', 'Aluminum', 'Other metals', 'Concrete', 'Composites',
              'Rubber', 'Polymers', 'Wood', 'Soil and rock'}
LICENSES = ('CC BY 4.0', 'CC BY', 'Published formula', 'CC0', 'Own test data')


def tables(kind):
    for material in MATERIALS.values():
        for behavior in material['behaviors']:
            if behavior['type'] == kind:
                yield material, behavior['table']


class Data(unittest.TestCase):

    def test_number_of_materials(self):
        self.assertGreaterEqual(len(MATERIALS), 60)

    def test_fields(self):
        names = set()
        for key, m in MATERIALS.items():
            with self.subTest(key):
                self.assertRegex(key, r'^[a-z0-9-]+$')
                self.assertRegex(m['abaqus_name'], r'^[A-Za-z][A-Za-z0-9_]{1,37}$')
                self.assertNotIn(m['abaqus_name'].lower(), names)
                names.add(m['abaqus_name'].lower())
                self.assertIn(m['category'], CATEGORIES)
                self.assertTrue(m['name'] and m['model'] and m['tags'])
                source = m['source']
                self.assertTrue(source['citation'] and source['where'])
                self.assertTrue(source['license'].startswith(LICENSES))
                if source.get('doi'):
                    self.assertRegex(source['doi'], r'^10\.\d{4,}/\S+$')
                self.assertNotIn('?', library.ascii_text(m['name']))
                for line in library.source_lines(m) + library.notes(m):
                    self.assertNotIn('?', library.ascii_text(line), line)

    def test_file_names(self):
        for folder, _, files in os.walk(library.DATA_DIR):
            for name in files:
                self.assertIn(name[:-5], MATERIALS)

    def test_behaviors(self):
        for key, m in MATERIALS.items():
            with self.subTest(key):
                kinds = [b['type'] for b in m['behaviors']]
                self.assertEqual(len(kinds), len(set(kinds)))
                # A member such as .plastic must exist before it is used.
                made = set()
                for b in m['behaviors']:
                    path = library.BEHAVIORS[b['type']][1]
                    for member in path[:-1]:
                        self.assertIn(member.lower(), made)
                    made.add(path[-1].lower())
                    if b.get('temperature_dependent'):
                        last = [row[-1] for row in b['table']]
                        self.assertEqual(last, sorted(set(last)))
                        self.assertGreater(last[0], 0.0)
                    for units in library.UNIT_NAMES:
                        library.behavior_table(b, units)
                self.assertTrue(any(k.startswith(('elastic', 'hyperelastic'))
                                    for k in kinds))

    def test_plausible_si_values(self):
        limits = {'density': (300, 20000), 'elastic_isotropic': (1e7, 4.2e11),
                  'conductivity': (0.1, 420), 'specific_heat': (100, 6000),
                  'expansion': (5e-6, 3e-4), 'inelastic_heat_fraction': (.5, 1)}
        for kind, (low, high) in limits.items():
            for m, table in tables(kind):
                for row in table:
                    self.assertTrue(low <= row[0] <= high, (m['id'], kind, row))
        for m, table in tables('elastic_isotropic'):
            for row in table:
                self.assertTrue(0.0 <= row[1] < 0.5, m['id'])


class Physics(unittest.TestCase):

    def test_plastic_curves(self):
        for m, table in tables('plastic_isotropic'):
            with self.subTest(m['id']):
                self.assertEqual(table[0][1], 0.0)
                if len(table[0]) == 2 or table[0][2] == table[-1][2]:
                    for a, b in zip(table, table[1:]):
                        self.assertGreater(b[1], a[1])
                        self.assertGreaterEqual(b[0], a[0])

    def test_johnson_cook(self):
        for m, table in tables('plastic_johnson_cook'):
            a, b, n, exponent, melt, room = table[0]
            self.assertTrue(a > 0 and b > 0 and n > 0 and exponent > 0, m['id'])
            self.assertTrue(273 <= room < 310 < melt, m['id'])
        for m, table in tables('damage_johnson_cook'):
            d1, d2, d3 = table[0][:3]
            strain = [d1 + d2 * math.exp(-d3 * t) for t in (-1 / 3., 1 / 3., 1.)]
            self.assertGreater(strain[1], 0.0, m['id'])
            self.assertTrue(strain[0] >= strain[1] >= strain[2], m['id'])
            jc = [b for b in m['behaviors'] if b['type'] == 'plastic_johnson_cook']
            rate = [b for b in m['behaviors'] if b['type'] == 'rate_johnson_cook']
            self.assertEqual(table[0][5:7], jc[0]['table'][0][4:6])
            self.assertEqual(table[0][7], rate[0]['table'][0][1])

    def test_lamina_is_stable(self):
        for m, table in tables('elastic_lamina'):
            e1, e2, nu12, g12, g13, g23 = table[0]
            self.assertLess(abs(nu12), math.sqrt(e1 / e2), m['id'])
            self.assertTrue(min(e1, e2, g12, g13, g23) > 0)
            self.assertGreater(e1, e2)

    def test_engineering_constants_are_stable(self):
        for m, table in tables('elastic_engineering_constants'):
            e1, e2, e3, n12, n13, n23, g12, g13, g23 = table[0]
            n21, n31, n32 = n12 * e2 / e1, n13 * e3 / e1, n23 * e3 / e2
            self.assertLess(abs(n12), math.sqrt(e1 / e2))
            self.assertLess(abs(n13), math.sqrt(e1 / e3))
            self.assertLess(abs(n23), math.sqrt(e2 / e3))
            self.assertGreater(1 - n12 * n21 - n23 * n32 - n31 * n13
                               - 2 * n21 * n32 * n13, 0, m['id'])

    def test_concrete(self):
        for material in MATERIALS.values():
            rows = {b['type']: b['table'] for b in material['behaviors']}
            if 'concrete_damaged_plasticity' not in rows:
                continue
            modulus = rows['elastic_isotropic'][0][0]
            hard, dc = (rows['concrete_compression_hardening'],
                        rows['concrete_compression_damage'])
            stiff, dt = (rows['concrete_tension_stiffening'],
                         rows['concrete_tension_damage'])
            self.assertTrue(hard[0][1] == dc[0][1] == stiff[0][1] == 0.0)
            # Abaqus: plastic strain = inelastic strain - d/(1-d) stress/E
            plastic = [x - d / (1 - d) * s / modulus
                       for (s, x), (d, _) in zip(hard, dc)]
            self.assertEqual(plastic, sorted(plastic), material['id'])
            for units in library.UNIT_NAMES:
                used = library.included(material, units)
                kinds = [b['type'] for b in used]
                if units == SI:
                    self.assertNotIn('concrete_tension_damage', kinds)
                    self.assertIn('metre', ' '.join(library.notes(material, units)))
                    continue
                one = library.UNIT_SYSTEMS[units][0]      # specimen length = 1
                plastic = [w * one - d / (1 - d) * s / modulus
                           for (s, w), (d, _) in zip(stiff, dt)]
                self.assertEqual(plastic, sorted(plastic), (material['id'], units))
            self.assertGreater(stiff[-1][0], 0.0105 * stiff[0][0])

    def test_rubber_is_stable(self):
        """Uniaxial nominal stress must grow with the stretch (0.6 to 1.8)."""
        for material in MATERIALS.values():
            for b in material['behaviors']:
                if not b['type'].startswith('hyperelastic'):
                    continue
                for row in b['table']:
                    kind = b['type'][13:]

                    def stress(x):
                        i1 = x * x + 2 / x
                        base = x - 1 / x ** 2
                        if kind == 'neo_hooke':
                            return 2 * base * row[0]
                        if kind == 'mooney_rivlin':
                            return 2 * base * (row[0] + row[1] / x)
                        if kind == 'yeoh':
                            return 2 * base * (row[0] + 2 * row[1] * (i1 - 3)
                                               + 3 * row[2] * (i1 - 3) ** 2)
                        terms = int(kind[-1])
                        return sum(2 * row[2 * i] / row[2 * i + 1] * (
                            x ** (row[2 * i + 1] - 1)
                            - x ** (-row[2 * i + 1] / 2 - 1)) for i in range(terms))
                    values = [stress(0.6 + 0.02 * i) for i in range(61)]
                    self.assertEqual(values, sorted(values), (material['id'], row))
                    self.assertAlmostEqual(stress(1.0), 0.0)

    def test_steel_s355_curve(self):
        curve = [b for b in MATERIALS['steel-s355']['behaviors']
                 if b['type'] == 'plastic_isotropic'][0]['table']
        fy, fu = 355.0, 490.0
        self.assertAlmostEqual(curve[0][0] / 1e6, fy * (1 + fy / 210e3), 1)
        eu = 0.6 * (1 - fy / fu)
        self.assertAlmostEqual(curve[-1][0] / 1e6, fu * (1 + eu), 1)
        self.assertAlmostEqual(
            curve[-1][1], math.log(1 + eu) - fu * (1 + eu) / 210e3, 4)


class Units(unittest.TestCase):

    def check(self, value, quantity, units, expected, temperature='Celsius'):
        result = library.convert(value, quantity, units, temperature)
        self.assertAlmostEqual(result / expected, 1.0, 5)

    def test_known_conversions(self):
        self.check(7850, 'density', SI_MM, 7.85e-9)
        self.check(7850, 'density', KG_MS, 7.85e-6)
        self.check(7850, 'density', INCH, 7.345445e-4)
        self.check(2.1e11, 'stress', SI_MM, 210000)
        self.check(2.1e11, 'stress', KG_MS, 210)
        self.check(6.894757e6, 'stress', INCH, 1000)
        self.check(1e-9, 'compliance', SI_MM, 1e-3)
        self.check(12000, 'energy_per_area', SI_MM, 12)
        self.check(175.1268, 'energy_per_area', INCH, 1)
        self.check(500, 'specific_heat', SI_MM, 5e8)
        self.check(500, 'specific_heat', KG_MS, 500 * 1e6 / 1e6)
        self.check(50, 'conductivity', SI_MM, 50)
        self.check(50, 'conductivity', KG_MS, 50 * 1e3 / 1e9)
        self.check(1.0, 'rate', KG_MS, 1e-3)
        self.check(1e-3, 'length', SI_MM, 1.0)
        self.check(0.0254, 'length', INCH, 1.0)
        self.check(1.2e-5, 'expansion', SI_MM, 1.2e-5 / 1.8, 'Fahrenheit')
        self.check(4186.8, 'specific_heat', INCH, 4186.8 / 0.0254 ** 2 / 1.8,
                   'Fahrenheit')

    def test_temperatures(self):
        for name, value in (('Kelvin', 373.15), ('Celsius', 100.0),
                            ('Fahrenheit', 212.0)):
            self.assertAlmostEqual(library.convert(
                373.15, 'temperature', SI, name), value)

    def test_unit_systems_are_consistent(self):
        """Wave speed, thermal diffusivity and rho*c are independent checks."""
        for units, (length, mass, time) in library.UNIT_SYSTEMS.items():
            def c(value, quantity):
                return library.convert(value, quantity, units)
            speed = math.sqrt(c(2.1e11, 'stress') / c(7850, 'density'))
            self.assertAlmostEqual(
                speed / (math.sqrt(2.1e11 / 7850) * length / time), 1.0, 9)
            diffusivity = c(50, 'conductivity') / (
                c(7850, 'density') * c(500, 'specific_heat'))
            self.assertAlmostEqual(
                diffusivity / (50 / 7850. / 500 * length ** 2 / time), 1.0, 9)


class Cards(unittest.TestCase):

    def test_input_cards(self):
        for m in MATERIALS.values():
            for units in library.UNIT_NAMES:
                text = library.input_card(m, units)
                text.encode('ascii')
                lines = text.splitlines()
                self.assertTrue(all(len(x) <= 256 for x in lines))
                self.assertEqual(sum(x.startswith('*Material') for x in lines), 1)
                body = lines[[x.startswith('*Material') for x in lines].index(True):]
                rows, pending = [], []
                for line in body[1:]:
                    if line.startswith('*'):
                        rows.append((line, []))
                        continue
                    values = line.split(',')
                    more = values[-1].strip() == ''
                    pending += [float(v) for v in values if v.strip()]
                    self.assertLessEqual(len([v for v in values if v.strip()]), 8)
                    if not more:
                        rows[-1][1].append(tuple(pending))
                        pending = []
                expected = [(library.behavior_keyword(b), list(
                    library.behavior_table(b, units)))
                    for b in library.included(m, units)]
                self.assertEqual(rows, expected, m['id'])

    def test_options(self):
        m = MATERIALS['steel-aisi-1045-jc']
        text = library.input_card(m, damage=False, thermal=False)
        self.assertNotIn('*Damage', text)
        self.assertNotIn('*Specific Heat', text)
        self.assertIn('*Plastic, hardening=JOHNSON COOK\n'
                      ' 553.1, 600.8, 0.234, 1., 1459.85, 19.85', text)

    def test_reference_temperature(self):
        m = MATERIALS['steel-s355-fire']
        self.assertIn('*Expansion, zero=20.\n', library.input_card(m))
        self.assertIn('*Expansion, zero=293.15\n',
                      library.input_card(m, SI, 'Kelvin'))

    def test_ready_cards_are_current(self):
        folder = os.path.join(ROOT, 'inp_cards')
        sys.path.insert(0, os.path.join(ROOT, 'tools'))
        import write_cards
        expected = write_cards.cards()
        found = {}
        for root, _, files in os.walk(folder):
            for name in files:
                path = os.path.join(root, name)
                with open(path, encoding='ascii') as handle:
                    found[os.path.relpath(path, folder).replace(os.sep, '/')] = \
                        handle.read()
        self.assertEqual(sorted(found), sorted(expected),
                         'Run: python tools/write_cards.py')
        self.assertEqual(found, expected, 'Run: python tools/write_cards.py')

    def test_search(self):
        found = library.search(MATERIALS, '', 'carbon hashin')
        self.assertTrue(found)
        self.assertTrue(all(m['category'] == 'Composites' for m in found))
        self.assertEqual(library.search(MATERIALS, 'Rubber', 'S355'), [])


# ------------------------------------------- stand-ins for the Abaqus modules

class Recorder:
    """Stands for a Material object and records every scripting call."""

    def __init__(self):
        self.calls = []

    def __getattr__(self, name):
        if name[0].islower():
            made = [c[0] for c in self.calls]
            if name[0].upper() + name[1:] not in made:
                raise AttributeError(name)
            return self

        def call(**arguments):
            self.calls.append((name, arguments))
        return call


class Model:
    def __init__(self):
        self.materials = {}

    def Material(self, name, description):
        self.materials[name] = Recorder()
        self.materials[name].description = description
        return self.materials[name]


class Kernel(unittest.TestCase):

    def setUp(self):
        constants = types.ModuleType('abaqusConstants')
        for name in ('LAMINA ENGINEERING_CONSTANTS JOHNSON_COOK ENERGY '
                     'DISPLACEMENT NEO_HOOKE MOONEY_RIVLIN YEOH OGDEN COMBINED '
                     'PARAMETERS ON OFF').split():
            setattr(constants, name, '<%s>' % name)
        self.mdb = types.SimpleNamespace(models={'Model-1': Model()})
        abaqus = types.ModuleType('abaqus')
        abaqus.mdb = self.mdb
        fakes = {'abaqusConstants': constants, 'abaqus': abaqus,
                 'material': types.ModuleType('material')}
        self.old = {k: sys.modules.get(k) for k in fakes}
        sys.modules.update(fakes)
        sys.modules.pop('mecamat.kernel', None)
        import mecamat.kernel as kernel
        kernel.print = lambda *a: self.printed.append(a[0])
        self.printed, self.kernel = [], kernel

    def tearDown(self):
        sys.modules.pop('mecamat.kernel', None)
        for key, module in self.old.items():
            if module is None:
                del sys.modules[key]
            else:
                sys.modules[key] = module

    def test_every_material_in_every_unit_system(self):
        for key in MATERIALS:
            for units in library.UNIT_NAMES:
                new = self.kernel.addMaterial('Model-1', key, units, 'Kelvin')
                self.assertEqual(len(new.calls), len(
                    library.included(MATERIALS[key], units)))
                new.description.encode('ascii')

    def test_arguments(self):
        new = self.kernel.addMaterial('Model-1', 'steel-s355-fire')
        calls = dict(new.calls)
        self.assertEqual(calls['Expansion']['zero'], 20.0)
        self.assertEqual(calls['Expansion']['temperatureDependency'], '<ON>')
        self.assertEqual(calls['Density'], {'table': ((7.85e-9,),)})
        new = self.kernel.addMaterial('Model-1', 'steel-15-5ph-cyclic')
        calls = dict(new.calls)
        self.assertEqual(calls['Plastic'], {
            'hardening': '<COMBINED>', 'dataType': '<PARAMETERS>',
            'numBackstresses': 3, 'table': (
                (1067.6, 350000.0, 9000.0, 42849.0, 597.0, 2985.0, 3.5),)})
        self.assertEqual(calls['CyclicHardening']['parameters'], '<ON>')

    def test_names_are_never_overwritten(self):
        for _ in range(3):
            self.kernel.addMaterial('Model-1', 'steel-s355')
        self.assertEqual(sorted(self.mdb.models['Model-1'].materials),
                         ['Steel_S355', 'Steel_S355-2', 'Steel_S355-3'])

    def test_errors_leave_no_material(self):
        with self.assertRaises(ValueError):
            self.kernel.addMaterial('Model-1', 'unknown')
        with self.assertRaises(ValueError):
            self.kernel.addMaterial('Model-9', 'steel-s355')
        create, self.kernel._create = self.kernel._create, None
        with self.assertRaises(TypeError):
            self.kernel.addMaterial('Model-1', 'steel-s355')
        self.kernel._create = create
        self.assertEqual(self.mdb.models['Model-1'].materials, {})

    def test_check_script(self):
        """Run tests/abaqus_check.py with stand-ins, also for sum()."""
        sys.path.insert(0, os.path.join(ROOT, 'tests'))
        import abaqus_check

        class Job:
            def __init__(self, name, inputFileName):
                self.name = name

            def submit(self, datacheckJob):
                with open(self.name + '.dat', 'w') as handle:
                    handle.write(' ***WARNING: SMALL\n             VALUE\n\n')
                with open(self.name + '.log', 'w') as handle:
                    handle.write('Abaqus JOB COMPLETED\n')

            def waitForCompletion(self):
                pass

        def model(name):
            self.mdb.models[name] = Model()

        self.mdb.Model, self.mdb.JobFromInputFile = model, Job
        for name in ('sum', 'min', 'max', 'abs', 'round', 'pow'):
            setattr(abaqus_check, name, None)
        old, screen = os.getcwd(), sys.__stdout__
        with tempfile.TemporaryDirectory() as folder:
            os.chdir(folder)
            try:
                sys.__stdout__ = open(os.devnull, 'w')
                abaqus_check.main()
                with open(abaqus_check.REPORT) as handle:
                    text = handle.read()
            finally:
                sys.__stdout__.close()
                sys.__stdout__ = screen
                os.chdir(old)
        self.assertIn('Materials created: %d, errors: 0' % (
            12 * len(MATERIALS)), text)
        self.assertEqual(text.count('0 different error messages, log file: '
                                    'Abaqus JOB COMPLETED'), 2)

    def test_card_file(self):
        with tempfile.TemporaryDirectory() as folder:
            first = self.kernel.writeInputCard('steel-s355', folder=folder)
            second = self.kernel.writeInputCard('steel-s355', folder=folder)
            self.assertNotEqual(first, second)
            with open(first) as handle:
                self.assertEqual(handle.read(),
                                 library.input_card(MATERIALS['steel-s355']))


class Window(unittest.TestCase):
    """The logic of the window, with stand-ins for the GUI Toolkit widgets."""

    def setUp(self):
        gui = types.ModuleType('abaqusGui')

        class Widget:
            ID_CLICKED_APPLY, APPLY, DISMISS = 1, 2, 4

            def __init__(self, *a, **k):
                self.items, self.value, self.index = [], '', 0

            def appendItem(self, text):
                self.items.append(text)

            def clearItems(self):
                self.items = []
                self.index = -1

            def getNumItems(self):
                return len(self.items)

            def isItemSelected(self, i):
                return i == self.index

            def selectItem(self, i):
                self.index = i

            def getCurrentItem(self):
                return self.index

            def getItemText(self, i):
                return self.items[i]

            def getText(self):
                return self.value

            def setText(self, text):
                self.value = text

            def getActionButton(self, i):
                return Widget()

            def processUpdates(self):
                pass

        class Keyword:
            TRUE_FALSE = 0

            def __init__(self, cmd, name, *a):
                self.value = self.default = a[-1]
                cmd.append(self)

            def getValue(self):
                return self.value

            def setValue(self, value):
                self.value = value

        class Command(list):
            def __init__(self, *a):
                list.__init__(self)
                self.arguments = a

            def setKeywordValuesToDefaults(self):
                for keyword in self:
                    keyword.value = keyword.default

        class Form:
            def __init__(self, owner):
                pass

        for name in ('AFXDataDialog AFXComboBox AFXTextField AFXList FXText '
                     'AFXVerticalAligner FXVerticalFrame FXHorizontalFrame '
                     'FXCheckButton').split():
            setattr(gui, name, type(name, (Widget,), {}))
        gui.AFXForm, gui.AFXGuiCommand = Form, Command
        gui.AFXStringKeyword = gui.AFXBoolKeyword = Keyword
        for name in ('DIALOG_ACTIONS_SEPARATOR DECOR_RESIZE LAYOUT_FILL_X '
                     'LAYOUT_FILL_Y FRAME_THICK FRAME_SUNKEN LIST_BROWSESELECT '
                     'AFXLIST_NO_AUTOCOMMIT LAYOUT_FIX_WIDTH '
                     'LAYOUT_FIX_HEIGHT TEXT_READONLY TEXT_WORDWRAP').split():
            setattr(gui, name, 0)
        gui.getCurrentContext = lambda: {'modelName': 'Model-1'}
        self.errors = []
        gui.showAFXErrorDialog = lambda owner, text: self.errors.append(text)
        self.buttons = []
        toolset = types.SimpleNamespace(
            registerGuiMenuButton=lambda **k: self.buttons.append(k))
        window = types.SimpleNamespace(getPluginToolset=lambda: toolset)
        gui.getAFXApp = lambda: types.SimpleNamespace(
            getAFXMainWindow=lambda: window)
        sys.modules['abaqusGui'] = gui

    def tearDown(self):
        for name in ('abaqusGui', 'mecamat.dialog', 'mecademyMaterialLibrary_plugin'):
            sys.modules.pop(name, None)

    def test_window(self):
        import mecademyMaterialLibrary_plugin  # noqa: F401
        form = self.buttons[0]['object']
        self.assertEqual(self.buttons[0]['kernelInitString'],
                         'import mecamat.kernel')
        self.assertEqual(form.cmd.arguments[1:3], ('run', 'mecamat.kernel'))
        dialog = form.getFirstDialog()
        self.assertEqual(form.modelKw.getValue(), 'Model-1')
        self.assertFalse(form.doCustomChecks())
        dialog.processUpdates()
        self.assertEqual(len(dialog.list.items), len(MATERIALS))
        self.assertTrue(form.doCustomChecks())
        dialog.text.value = 's355'
        dialog.processUpdates()
        self.assertEqual(len(dialog.list.items), 2)
        self.assertIn('S355', dialog.info.value)
        dialog.list.selectItem(1)
        form.unitsKw.setValue(SI)
        dialog.processUpdates()
        self.assertEqual(form.materialKw.getValue(), dialog.shown[1])
        self.assertIn('Units: SI (m', dialog.info.value)
        dialog.text.value = 'nothing like this'
        dialog.processUpdates()
        self.assertEqual(form.materialKw.getValue(), '')
        self.assertFalse(form.doCustomChecks())


class AbaqusCheck(unittest.TestCase):

    def test_element_input(self):
        sys.path.insert(0, os.path.join(ROOT, 'tests'))
        import abaqus_check
        for solver in ('standard', 'explicit'):
            text = abaqus_check.element_input(solver)
            text.encode('ascii')
            self.assertIn('*Preprint, model=YES', text)
            self.assertEqual(text.count('*Element,'), len(MATERIALS))
            self.assertEqual(text.count('*Material,'), len(MATERIALS))
            self.assertEqual(text.count('*Density'), len(MATERIALS))
            self.assertEqual('criterion=JOHNSON COOK' in text,
                             solver == 'explicit')
            for m in MATERIALS.values():
                self.assertRegex(text, 'material=%s\\b' % m['abaqus_name'])


    def test_messages(self):
        import abaqus_check
        text = [' MATERIAL NAME: RUBBER', '    UNIAXIAL TENSION: UNSTABLE AT 1.37',
                ' ***WARNING: SMALL', '             VALUE', '', ' other',
                ' ***WARNING: SMALL', '             VALUE', '']
        self.assertEqual(abaqus_check.messages(text), [
            '2 x ***WARNING: SMALL VALUE'])
        self.assertEqual(abaqus_check.stability(text), text[:2])


class Source(unittest.TestCase):

    def test_python_310_syntax(self):
        for folder, _, files in os.walk(ROOT):
            for name in files:
                if name.endswith('.py'):
                    with open(os.path.join(folder, name), encoding='utf-8') as f:
                        text = f.read()
                    ast.parse(text, name, feature_version=(3, 10))
                    if PLUGIN in folder:
                        text.encode('ascii')

    def test_readme_numbers(self):
        with open(os.path.join(ROOT, 'README.md'), encoding='utf-8') as handle:
            text = handle.read()
        self.assertIn('%d materials' % len(MATERIALS), text)
        for m in MATERIALS.values():
            self.assertIn(m['name'], text)
        for link in re.findall(r'\]\((?!https?:)([^)#]+)\)', text):
            self.assertTrue(os.path.exists(os.path.join(ROOT, link)), link)


if __name__ == '__main__':
    unittest.main()
