"""Window of the Mecademy Material Library (Abaqus GUI Toolkit)."""
from abaqusGui import *

from mecamat import library

ALL = 'All categories'
ADD = 'Add to model'
WRITE = 'Write .inp card'


FILL = LAYOUT_FILL_X | LAYOUT_FILL_Y


def _start_size(parent, width, height):
    """An empty frame that gives its parent a size when the window opens.

    The widgets next to it use the FILL hints, so they still follow the window.
    """
    FXHorizontalFrame(parent, LAYOUT_FIX_WIDTH | LAYOUT_FIX_HEIGHT,
                      0, 0, width, height, 0, 0, 0, 0)


class MaterialForm(AFXForm):
    """Collects the choices and sends one command to the kernel."""

    def __init__(self, owner):
        AFXForm.__init__(self, owner)
        self.cmd = AFXGuiCommand(self, 'run', 'mecamat.kernel', False)
        self.modelKw = AFXStringKeyword(self.cmd, 'modelName', True, '')
        self.materialKw = AFXStringKeyword(self.cmd, 'materialId', True, '')
        self.unitsKw = AFXStringKeyword(
            self.cmd, 'units', True, library.DEFAULT_UNITS)
        self.temperatureKw = AFXStringKeyword(
            self.cmd, 'temperature', True, 'Celsius')
        self.damageKw = AFXBoolKeyword(
            self.cmd, 'damage', AFXBoolKeyword.TRUE_FALSE, True, True)
        self.thermalKw = AFXBoolKeyword(
            self.cmd, 'thermal', AFXBoolKeyword.TRUE_FALSE, True, True)
        self.inpKw = AFXBoolKeyword(
            self.cmd, 'inp', AFXBoolKeyword.TRUE_FALSE, True, False)

    def getFirstDialog(self):
        self.cmd.setKeywordValuesToDefaults()
        self.modelKw.setValue(getCurrentContext()['modelName'])
        return MaterialDialog(self)

    def doCustomChecks(self):
        if not self.materialKw.getValue():
            showAFXErrorDialog(getAFXApp().getAFXMainWindow(),
                               'Select a material from the list first.')
            return False
        return True


class MaterialDialog(AFXDataDialog):

    def __init__(self, form):
        AFXDataDialog.__init__(
            self, form, 'Mecademy Material Library',
            self.APPLY | self.DISMISS, DIALOG_ACTIONS_SEPARATOR | DECOR_RESIZE)
        self.getActionButton(self.ID_CLICKED_APPLY).setText('Apply')
        self.form = form
        self.materials = library.load()
        self.shown = []          # ids of the materials in the list
        self.filter = None       # last category and search text
        self.view = None         # last material and options in the text area

        main = FXHorizontalFrame(self, FILL)

        left = FXVerticalFrame(main, FILL)
        _start_size(left, 340, 1)
        self.category = AFXComboBox(left, 26, 12, 'Category:')
        self.category.appendItem(ALL)
        for name in library.categories(self.materials):
            self.category.appendItem(str(name))
        self.text = AFXTextField(left, 28, 'Search:')
        box = FXVerticalFrame(left, FRAME_THICK | FRAME_SUNKEN | FILL,
                              0, 0, 0, 0, 0, 0, 0, 0)
        self.list = AFXList(box, 18, None, 0, LIST_BROWSESELECT
                            | AFXLIST_NO_AUTOCOMMIT | FILL)

        right = FXVerticalFrame(main, FILL)
        _start_size(right, 600, 1)
        area = FXHorizontalFrame(right, FILL, 0, 0, 0, 0, 0, 0, 0, 0)
        _start_size(area, 1, 340)
        frame = FXVerticalFrame(area, FRAME_THICK | FRAME_SUNKEN | FILL,
                                0, 0, 0, 0, 0, 0, 0, 0)
        self.info = FXText(frame, None, 0,
                           FILL | TEXT_READONLY | TEXT_WORDWRAP)
        aligner = AFXVerticalAligner(right)
        self.model = AFXTextField(aligner, 28, 'Model:', form.modelKw, 0)
        units = AFXComboBox(aligner, 38, len(library.UNIT_NAMES), 'Units:',
                            form.unitsKw, 0)
        for name in library.UNIT_NAMES:
            units.appendItem(name)
        degrees = AFXComboBox(aligner, 38, len(library.TEMPERATURES),
                              'Temperature:', form.temperatureKw, 0)
        for name in library.TEMPERATURES:
            degrees.appendItem(name)
        FXCheckButton(right, 'Include damage data', form.damageKw, 0)
        FXCheckButton(right, 'Include thermal data', form.thermalKw, 0)
        FXCheckButton(right, 'Write an .inp card to the work directory '
                      'instead of adding to the model', form.inpKw, 0)

    def processUpdates(self):
        """Called by Abaqus/CAE in every update cycle: work only on changes."""
        AFXDataDialog.processUpdates(self)
        category = self.category.getItemText(self.category.getCurrentItem())
        state = (category, self.text.getText())
        if state != self.filter:
            self.filter = state
            self.fill('' if category == ALL else category, state[1])
        index = self.selected()
        chosen = self.shown[index] if 0 <= index < len(self.shown) else ''
        if chosen != self.form.materialKw.getValue():
            self.form.materialKw.setValue(chosen)
        view = (chosen, self.form.unitsKw.getValue(),
                self.form.temperatureKw.getValue(),
                self.form.damageKw.getValue(), self.form.thermalKw.getValue())
        if view != self.view:
            self.view = view
            self.info.setText(self.describe(*view))

    def fill(self, category, text):
        found = library.search(self.materials, category, text)
        self.shown = [m['id'] for m in found]
        self.list.clearItems()
        for material in found:
            self.list.appendItem(library.ascii_text(material['name']))
        if found:
            self.list.selectItem(0)

    def selected(self):
        for index in range(self.list.getNumItems()):
            if self.list.isItemSelected(index):
                return index
        return -1

    def describe(self, chosen, units, temperature, damage, thermal):
        if not chosen:
            return 'No material matches your search.'
        text = library.summary(self.materials[chosen], units, temperature,
                               damage, thermal)
        return library.ascii_text(text)
