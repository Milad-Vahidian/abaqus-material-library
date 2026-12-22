# Mecademy Material Library for Abaqus

A free and open material library for Abaqus 2024 and newer (Python 3.10+).

Abaqus/CAE can store material libraries, but you have to fill them yourself. This plug-in gives you a library that is already filled: choose a material, choose your unit system, and it creates the complete material in your model. Every value comes with its source, so you can check it and cite it.

- 68 materials: steels, aluminum, titanium, nickel alloys, concrete, composites, rubbers, polymers, wood, soil and rock
- Ready models, not only elastic data: Johnson-Cook, Chaboche, concrete damaged plasticity, Hashin damage, Yeoh, Ogden, Mooney-Rivlin, Mohr-Coulomb
- Four unit systems, and temperatures in Celsius, Kelvin or Fahrenheit
- Ready `.inp` cards if you do not use Abaqus/CAE
- Easy to extend: one small text file for each material

![The plug-in window in Abaqus/CAE 2024](docs/window.png)

> **Version 1.0.0.** Tested in Abaqus 2024: every material was created in every unit system without an error, and the data checks in Abaqus/Standard and Abaqus/Explicit finished without an error. A data check shows that Abaqus accepts the definitions. It does not replace a comparison with your own test data.

## Install the plug-in

1. Download this repository (Code > Download ZIP) and unzip it.
2. Copy the folder `MecademyMaterialLibrary` into the folder `abaqus_plugins` in your home directory. On Windows this is `C:\Users\<your name>\abaqus_plugins`. Create `abaqus_plugins` if it does not exist.
3. Restart Abaqus/CAE.

The result must look like this:

```
abaqus_plugins
  MecademyMaterialLibrary
    mecademyMaterialLibrary_plugin.py
    mecamat
```

Many Windows installations also have a central plug-in folder for all users, for example `C:\SIMULIA\CAE\plugins\2024`. If you have it, you can copy `MecademyMaterialLibrary` there instead. Windows may ask for administrator rights. Use only one of the two places.

You can also put the folder in `abaqus_plugins` inside your work directory, if you want the plug-in for one project only.

## Use the plug-in

1. Open **Plug-ins > Mecademy > Material Library...**
2. Choose a category, or type words in the search field, for example `s355`, `carbon hashin` or `rubber temperature`.
3. Select a material. The window shows all values, the notes and the source.
4. Choose the **unit system of your model** and the temperature scale.
5. Remove the damage or thermal data if you do not need them.
6. Click **Apply**. The material is now in your model. Create a section with it as usual.

The library never overwrites a material. If the name exists, the new one gets a number, for example `Steel_S355-2`.

### Unit systems

| Name in the plug-in | Length | Mass | Time | Force | Stress | Density of steel | E of steel |
| --- | --- | --- | --- | --- | --- | --- | --- |
| SI-mm (default) | mm | tonne | s | N | MPa | 7.85e-9 | 210000 |
| SI | m | kg | s | N | Pa | 7850 | 2.1e11 |
| mm-kg-ms | mm | kg | ms | kN | GPa | 7.85e-6 | 210 |
| US-inch | in | lbf s²/in | s | lbf | psi | 7.35e-4 | 3.05e7 |

## Use the ready input file cards

The folder [inp_cards](inp_cards) has every material in every unit system, with temperatures in Celsius. Copy the block into your input file, or include it:

```
*Include, input=Steel_S355.inp
```

## Use it in your own scripts

```python
import sys
sys.path.append(r'C:\Users\<your name>\abaqus_plugins\MecademyMaterialLibrary')
from mecamat import kernel

kernel.addMaterial(
    modelName='Model-1',
    materialId='steel-s355',
    units='SI-mm (mm, tonne, s, N, MPa)',
    temperature='Celsius',
    damage=True,
    thermal=True)
```

The `materialId` is the name of the file in [the materials folder](MecademyMaterialLibrary/mecamat/materials) without `.json`.

## Before you trust the results

- **Check the values against your own data.** Real materials differ between producers, heat treatments and test methods. The library is a starting point, not a design certificate.
- **Read the notes of the material.** They list every assumption, for example a reference strain rate that the source does not state, and obvious printing errors that were corrected.
- **Use one unit system in the whole model.** Abaqus does not check units.
- **Johnson-Cook damage** works in Abaqus/Explicit. The library gives damage initiation only. Add damage evolution yourself, because it depends on your element size. The parameter d3 is stored for the Abaqus formula, which has the opposite sign of many papers.
- **Hashin damage and orthotropic materials** need a material orientation.
- **Rubber with D = 0** is incompressible and needs hybrid elements in Abaqus/Standard.
- **Temperature-dependent materials** need an initial temperature (predefined field).

## Add your own material

One material is one JSON file. Copy a similar file in [the materials folder](MecademyMaterialLibrary/mecamat/materials), change it and restart Abaqus/CAE. **All values are in SI units (m, kg, s, Pa) with temperatures in kelvin.** The plug-in converts them.

```json
{
 "id": "my-steel",
 "name": "My steel (tested in our lab)",
 "abaqus_name": "My_steel",
 "category": "Steel",
 "model": "Elastic-plastic, isotropic hardening",
 "tags": ["structural steel", "tensile test"],
 "behaviors": [
  {"type": "density", "table": [[7850.0]]},
  {"type": "elastic_isotropic", "table": [[2.05e11, 0.3]]},
  {"type": "plastic_isotropic", "table": [[3.8e8, 0.0], [4.6e8, 0.05], [5.2e8, 0.12]]}
 ],
 "source": {
  "citation": "Name of the paper, standard or test report",
  "doi": "10.xxxx/xxxxx",
  "where": "Table 2",
  "license": "CC BY 4.0"
 },
 "notes": ["True stress and logarithmic plastic strain."]
}
```

Leave out `doi` if your source has none, for example your own test.

A behavior can depend on temperature. Add `"temperature_dependent": true` and put the temperature in kelvin at the end of each row.

[CONTRIBUTING.md](CONTRIBUTING.md) lists all behavior types with the order of their columns, explains how to add a new type, and tells you how to share your material with other users.

## How the library is built

```
MecademyMaterialLibrary/                the plug-in, the only folder you install
  mecademyMaterialLibrary_plugin.py     adds the menu item
  mecamat/library.py                    data, units and input cards (no Abaqus needed)
  mecamat/kernel.py                     creates the material in the model
  mecamat/dialog.py                     the window
  mecamat/materials/                    one JSON file for each material
inp_cards/                              ready input file cards (generated)
tools/formula_materials.py              creates the concrete and structural steel data
tools/write_cards.py                    creates inp_cards and the table below
tests/                                  automatic tests, and one check that runs in Abaqus
docs/                                   pictures for this page
```

Run the tests with any Python 3.10 or newer:

```
python -m unittest discover -s tests
```

With Abaqus you can also check the whole library. This creates every material in every unit system, runs one data check in Abaqus/Standard and one in Abaqus/Explicit, and writes `abaqus_check_report.txt`:

```
abaqus cae noGUI=tests/abaqus_check.py
```

## Materials and sources

<!-- materials -->
| Category | Material | Model | Source |
| --- | --- | --- | --- |
| Aluminum | Aluminum 2024-T3 (Johnson-Cook) | Johnson-Cook plasticity and damage | [Klosak M, 2021](https://doi.org/10.3390/ma14154268) |
| Aluminum | Aluminum 5083-H116 (Johnson-Cook) | Johnson-Cook plasticity and damage | [Lanzetta M, 2021](https://doi.org/10.3390/ma14143789) |
| Aluminum | Aluminum 6061-T6 (Johnson-Cook) | Johnson-Cook plasticity and damage | [Al-Rifaie H, 2019](https://doi.org/10.3390/ma12162573) |
| Aluminum | Aluminum 7075-T6 (Johnson-Cook) | Johnson-Cook plasticity and damage | [Al-Rifaie H, 2019](https://doi.org/10.3390/ma12162573) |
| Composites | Carbon/epoxy IM7/8552 UD ply (Hashin) | Orthotropic lamina with Hashin damage | [Zhang Y, 2024](https://doi.org/10.3390/ma17215176) |
| Composites | Carbon/epoxy T300/5208 UD ply (Hashin) | Orthotropic lamina with Hashin damage | [Gök O, 2026](https://doi.org/10.3390/polym18111290) |
| Composites | Carbon/epoxy UD ply, E1 = 140 GPa (Hashin) | Orthotropic lamina with Hashin damage initiation | [Li J, 2026](https://doi.org/10.3390/polym18030344) |
| Composites | Carbon/epoxy UD ply, E1 = 86 GPa (Hashin) | Orthotropic lamina with Hashin damage | [Luo X, 2025](https://doi.org/10.3390/ma18153480) |
| Composites | Carbon/epoxy X850/IM+ UD ply (Hashin) | Orthotropic lamina with Hashin damage initiation | [Xu W, 2022](https://doi.org/10.3390/polym14091744) |
| Composites | E-glass/polyester UD ply (Hashin) | Orthotropic lamina with Hashin damage | [Zhang Y, 2024](https://doi.org/10.3390/ma17215176) |
| Concrete | Concrete C20/25 (concrete damaged plasticity) | Concrete damaged plasticity (mean strength) | EN 1992-1-1, fib Model Code 2010 |
| Concrete | Concrete C25/30 (concrete damaged plasticity) | Concrete damaged plasticity (mean strength) | EN 1992-1-1, fib Model Code 2010 |
| Concrete | Concrete C30/37 (concrete damaged plasticity) | Concrete damaged plasticity (mean strength) | EN 1992-1-1, fib Model Code 2010 |
| Concrete | Concrete C35/45 (concrete damaged plasticity) | Concrete damaged plasticity (mean strength) | EN 1992-1-1, fib Model Code 2010 |
| Concrete | Concrete C40/50 (concrete damaged plasticity) | Concrete damaged plasticity (mean strength) | EN 1992-1-1, fib Model Code 2010 |
| Concrete | Concrete C50/60 (concrete damaged plasticity) | Concrete damaged plasticity (mean strength) | EN 1992-1-1, fib Model Code 2010 |
| Other metals | Brass (Johnson-Cook) | Johnson-Cook plasticity | [Scazzosi R, 2021](https://doi.org/10.3390/ma14030626) |
| Other metals | Copper (Johnson-Cook) | Johnson-Cook plasticity | [Heydari Astaraee A, 2022](https://doi.org/10.1038/s41598-022-22200-5) |
| Other metals | Inconel 690 (25 to 900 C) | Temperature-dependent elastic, perfectly plastic, thermal | [Liu C, 2024](https://doi.org/10.3390/ma17061338) |
| Other metals | Inconel 718 (Johnson-Cook) | Johnson-Cook plasticity and damage | [Wang B, 2018](https://doi.org/10.3390/ma11040461) |
| Other metals | Titanium Ti-6Al-4V (Johnson-Cook) | Johnson-Cook plasticity and damage | [Saleem W, 2020](https://doi.org/10.3390/ma13225236) |
| Other metals | Tungsten alloy (Johnson-Cook) | Johnson-Cook plasticity | [Wang Y, 2025](https://doi.org/10.3390/ma18081846) |
| Polymers | ABS (elastic, perfectly plastic) | Isotropic elastic, perfectly plastic | [Mian SH, 2023](https://doi.org/10.3390/polym15142993) |
| Polymers | HPLA, 3D printed (orthotropic elastic) | Orthotropic elastic (engineering constants) | [Stanciu MD, 2026](https://doi.org/10.3390/polym18050624) |
| Polymers | Nylon PA12, 3D printed (true stress-strain curve) | Elastic-plastic, isotropic hardening | [Han J, 2025](https://doi.org/10.3390/ma18030606) |
| Polymers | PEEK (Johnson-Cook) | Johnson-Cook plasticity | [Heydari Astaraee A, 2022](https://doi.org/10.1038/s41598-022-22200-5) |
| Polymers | PEEK, 3D printed (Johnson-Cook) | Johnson-Cook plasticity and damage | [Gómez-García D, 2026](https://doi.org/10.3390/polym18212639) |
| Polymers | PETG (elastic, perfectly plastic) | Isotropic elastic, perfectly plastic | [Mian SH, 2023](https://doi.org/10.3390/polym15142993) |
| Polymers | PLA (elastic, perfectly plastic) | Isotropic elastic, perfectly plastic | [Mian SH, 2023](https://doi.org/10.3390/polym15142993) |
| Polymers | Polypropylene PP (elastic, perfectly plastic) | Isotropic elastic, perfectly plastic | [Mian SH, 2023](https://doi.org/10.3390/polym15142993) |
| Rubber | Dragon Skin 10 silicone (Mooney-Rivlin) | Hyperelastic Mooney-Rivlin | [Jen N, 2022](https://doi.org/10.1016/j.isci.2022.104369) |
| Rubber | Ecoflex 00-50 silicone (Mooney-Rivlin) | Hyperelastic Mooney-Rivlin | [Jen N, 2022](https://doi.org/10.1016/j.isci.2022.104369) |
| Rubber | EPDM 60 Shore A (Yeoh) | Hyperelastic Yeoh | [Park H, 2026](https://doi.org/10.3390/polym18172115) |
| Rubber | EPDM 90 Shore A (Yeoh) | Hyperelastic Yeoh | [Park H, 2026](https://doi.org/10.3390/polym18172115) |
| Rubber | EPDM, unaged (Ogden N=1) | Hyperelastic Ogden, N = 1 | [Xie Z, 2025](https://doi.org/10.3390/ma18102236) |
| Rubber | Filled natural rubber, 20 to 110 C (Yeoh) | Hyperelastic Yeoh, temperature-dependent | [Zhang J, 2018](https://doi.org/10.1098/rsos.180951) |
| Rubber | Filled natural rubber, 283 to 393 K (Yeoh) | Hyperelastic Yeoh, temperature-dependent | [Fu X, 2021](https://doi.org/10.3390/polym13030369) |
| Rubber | NBR with thermal data (Mooney-Rivlin) | Hyperelastic Mooney-Rivlin | [Chen J, 2026](https://doi.org/10.3390/polym18222851) |
| Rubber | NBR, unaged (Yeoh) | Hyperelastic Yeoh | [Choi NY, 2025](https://doi.org/10.3390/polym17172316) |
| Rubber | Neoprene (Mooney-Rivlin) | Hyperelastic Mooney-Rivlin | [De la Cruz Sánchez BA, 2025](https://doi.org/10.3389/frobt.2025.1639524) |
| Rubber | NR/SBR rubber bumper, 77 Shore A (Yeoh) | Hyperelastic Yeoh | [Huri D, 2024](https://doi.org/10.3390/polym16172534) |
| Rubber | Phenyl silicone rubber, -70 to 25 C (neo-Hooke) | Hyperelastic neo-Hooke, temperature-dependent | [Shi H, 2026](https://doi.org/10.3390/polym18030350) |
| Rubber | Polyurethane elastomer (Mooney-Rivlin) | Hyperelastic Mooney-Rivlin | [De la Cruz Sánchez BA, 2025](https://doi.org/10.3389/frobt.2025.1639524) |
| Rubber | Rubber for viscoelastic dampers (Yeoh) | Hyperelastic Yeoh | [Mehrabi MH, 2017](https://doi.org/10.1371/journal.pone.0176480) |
| Rubber | Silicone rubber (Ogden N=3) | Hyperelastic Ogden, N = 3 | [Yamashita Y, 2023](https://doi.org/10.3390/polym15102266) |
| Soil and rock | Cement-treated soil, 6 % cement (Mohr-Coulomb) | Elastic, Mohr-Coulomb plasticity | [Yang Y, 2026](https://doi.org/10.3390/ma19214611) |
| Soil and rock | Fine sand (Mohr-Coulomb) | Elastic, Mohr-Coulomb plasticity | [Xu L, 2022](https://doi.org/10.1038/s41598-022-24728-y) |
| Soil and rock | Limestone (Mohr-Coulomb) | Elastic, Mohr-Coulomb plasticity | [Xu L, 2022](https://doi.org/10.1038/s41598-022-24728-y) |
| Soil and rock | Silty clay (Mohr-Coulomb) | Elastic, Mohr-Coulomb plasticity | [Xu L, 2022](https://doi.org/10.1038/s41598-022-24728-y) |
| Steel | Armor steel Armox 500T (Johnson-Cook) | Johnson-Cook plasticity and damage | [Zochowski P, 2021](https://doi.org/10.3390/ma15010018) |
| Steel | Armor steel Ramor 500 (Johnson-Cook) | Johnson-Cook plasticity | [Scazzosi R, 2021](https://doi.org/10.3390/ma14030626) |
| Steel | Stainless steel 15-5PH (Chaboche) | Combined hardening (Chaboche) for cyclic loading | [Li R, 2026](https://doi.org/10.3390/ma19112365) |
| Steel | Stainless steel 304 (Johnson-Cook) | Johnson-Cook plasticity and damage | [Karantza KD, 2024](https://doi.org/10.3390/ma17071471) |
| Steel | Stainless steel 316L (Johnson-Cook) | Johnson-Cook plasticity and damage | [Börner R, 2024](https://doi.org/10.3390/mi15060730) |
| Steel | Stainless steel PH13-8Mo (Chaboche) | Combined hardening (Chaboche) for cyclic loading | [Li R, 2026](https://doi.org/10.3390/ma19112365) |
| Steel | Stainless steel X17CrNi15-2 (Chaboche) | Combined hardening (Chaboche) for cyclic loading | [Li R, 2026](https://doi.org/10.3390/ma19112365) |
| Steel | Stainless steel X30CrMoN15-1 (Chaboche) | Combined hardening (Chaboche) for cyclic loading | [Sajjad HM, 2019](https://doi.org/10.3390/ma12111767) |
| Steel | Steel AISI 1045 (Johnson-Cook) | Johnson-Cook plasticity and damage | [Karantza KD, 2024](https://doi.org/10.3390/ma17215286) |
| Steel | Steel AISI 4340 (Johnson-Cook) | Johnson-Cook plasticity and damage | [Karantza KD, 2024](https://doi.org/10.3390/ma17215286) |
| Steel | Steel NICRO 12.1 (Johnson-Cook) | Johnson-Cook plasticity | [Alonso-Elías E, 2020](https://doi.org/10.3390/ma13194311) |
| Steel | Steel Weldox 460E (Johnson-Cook) | Johnson-Cook plasticity and damage | [Al-Rifaie H, 2020](https://doi.org/10.3390/ma13092121) |
| Steel | Structural steel S235 (true stress-strain curve) | Elastic-plastic, isotropic hardening | [Yun X, 2017](https://doi.org/10.1016/j.jcsr.2017.01.024) |
| Steel | Structural steel S275 (true stress-strain curve) | Elastic-plastic, isotropic hardening | [Yun X, 2017](https://doi.org/10.1016/j.jcsr.2017.01.024) |
| Steel | Structural steel S355 (true stress-strain curve) | Elastic-plastic, isotropic hardening | [Yun X, 2017](https://doi.org/10.1016/j.jcsr.2017.01.024) |
| Steel | Structural steel S355 at elevated temperature (20 to 1100 C) | Temperature-dependent elastic, perfectly plastic, thermal | EN 1993-1-2:2005 |
| Steel | Structural steel S420N (true stress-strain curve) | Elastic-plastic, isotropic hardening | [Yun X, 2017](https://doi.org/10.1016/j.jcsr.2017.01.024) |
| Steel | Structural steel S460N (true stress-strain curve) | Elastic-plastic, isotropic hardening | [Yun X, 2017](https://doi.org/10.1016/j.jcsr.2017.01.024) |
| Wood | Norway spruce C24 (orthotropic elastic) | Orthotropic elastic (engineering constants) | [Śliwa-Wieczorek K, 2024](https://doi.org/10.3390/ma17246055) |
<!-- /materials -->

## License and citation

- Code: MIT License, see [LICENSE](LICENSE).
- Material data files: CC BY 4.0, see [LICENSE-DATA.md](LICENSE-DATA.md). Please cite the original source of each material. It is shown in the plug-in and written in every card.
- To cite the library itself, see [CITATION.cff](CITATION.cff).

Abaqus is a trademark of Dassault Systèmes. This project is independent and is not affiliated with or endorsed by Dassault Systèmes.

Made by [Mecademy](https://mecademy.org), e-learning for mechanical engineers.
