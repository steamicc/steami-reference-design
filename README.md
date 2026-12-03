# STeaMi Reference Design

Welcome to the repository for the **STeaMi Reference Design**. This repository contains all the electronic and mechanical design files for the STeaMi learning board, a versatile and feature-rich platform for teaching programming and electronics.

## Overview
[STeaMi](https://www.steami.cc/) is an educational board aimed at introducing students, educators, and enthusiasts to the basics of programming, electronics, and STEM concepts. The board is designed with simplicity and versatility in mind, providing a powerful platform for learning through hands-on experience.

<img src="https://github.com/steamicc/assets/blob/main/Steami.png?raw=true"/>

The **STeaMi board** is built around the **STM32WB55 microcontroller** and is designed to offer:

- **Connectivity:** BLE (Bluetooth Low Energy) communication capabilities.
- **Extensibility:** Integration options with Jacdac and Qwiic connectors.
- **Versatility:** A wide array of onboard sensors.
- **Compatibility:** Seamless integration with the **micro:bit ecosystem**, allowing educators to continue using existing materials while leveraging the advanced capabilities of STeaMi when needed.

This board is an essential tool for educators aiming to explore STEAM (Science, Technology, Engineering, Arts, Mathematics) education.

## Key Features

### Hardware
- **Microcontroller:** STM32WB55 with dual-core architecture (ARM Cortex-M4 and Cortex-M0+).
- **BLE Support:** Bluetooth Low Energy for IoT and wireless communication projects.
- **Connectors:**
  - **Jacdac:** For chaining external modules and simplifying connections.
  - **Qwiic:** For seamless sensor and peripheral integration.
- **Onboard Sensors:**
  - Environmental sensors (temperature, humidity, pressure).
  - Motion sensors (accelerometer, gyroscope, magnetometer).
  - Proximity, light, and other utility sensors.

### Compatibility
- **micro:bit Ecosystem:** Fully compatible, allowing educators to reuse existing peripherals and lessons.
- **Plug-and-play Design:** Simplifies adoption in classrooms and workshops.

### Mechanical Design
- Compact form factor, ensuring ease of use.
- Mounting options compatible with standard educational kits.

## Project Background
The STeaMi board was developed as part of the **I-NOVMICRO** project ([Learn more](https://campus-industriefutur-sud.com/i-novmicro/)) and the **MAGNETICS** project ([Learn more](https://www.magnetics.edu-up.fr/)). These initiatives aim to advance innovative tools for education and training.

## Board revisions

The board has gone through several revisions (the "IND" field of the title block). Only the **V1c** board (revision C) is deployed.

The history below is the revision table of the latest assembly drawing (`V1c-IndC/Assembly/STE01-CarteEducation-Assemblage-VerC.PDF`), which lists every revision, including those without a published file set. The schematic title blocks give slightly different dates for some revisions (A: 2021-08-19, B: 2024-02-06).

| Board | Revision | Date | Changes (from the title block) | Files |
|---|---|---|---|---|
| V1a | A | 2021-12-16 | Creation | [`V1a-IndA/`](V1a-IndA/) |
| V1a | A1 | 2022-02-01 | Update Power JACDAC | [`V1a-IndA/`](V1a-IndA/) (schematic only) |
| — | A2 | 2023-03-31 | Update LED5, Polygon, StackLayer | no file set |
| — | B | 2023-02-12 | I2C bus, F103 -> I2C1 & SPI2, RESET | no file set |
| V1b | B1 | 2024-06-27 | Add R110, R14 R15 4.7K | [`V1b-IndB1/`](V1b-IndB1/) |
| — | B2 | 2024-10-22 | Update impedance & gold fingers | no file set |
| V1c | C | 2025-07-17 | Update USB-C, Display, J3, J4 | [`V1c-IndC/`](V1c-IndC/) |

Notes on the files:

- B1: the title block says "R14 R15 4.7K", but the B1 bill of materials puts R15 and R16 at 4.7K and keeps R14 at 1.6K.
- A1: only the schematic exists; the V1a assembly drawing, 3D view, bill of materials and manufacturing files are revision A.
- B1 Altium sources: the local and server paths of the design office were removed without changing the size of any file, stream or record.
  - Sheets and PCB records (sheet template and its image, linked images, footprint libraries, and the PCB file name, which gave the internal server folder): the folder part of each path, from the drive letter to the last `\`, is now a relative prefix of the same length made of `.\` segments, whose first separator is doubled when the length is odd (`.\.\…\.\RES.PcbLib` or `.\\.\…\.\RES.PcbLib`). Both forms name the document's own folder; the file name at the end is kept. Altium does not find these files, as it did not find the original paths outside the design office.
  - 3D models embedded in the PCB (compressed STEP files): in the 16 models whose STEP header named a local folder (a download folder of the design office or a manufacturer's folder), the folder part of that name is now `./`, letters and digits, and `/`, of the same length. The characters are chosen so that the model checksum that Altium stores and the compressed size stay the same. The model geometry is unchanged.
- C: the pick and place file comes from the Altium variant "VerB_No_Bosh_sensor": U14 (BME280), LED1, R1, R80, C59 and C60 are in the bill of materials but not in the pick and place file. The revision C bill of materials was generated from the project "STE01-Carte_Education-VerB1.PrjPCB".

Until 2026-12-01, the revision B1 files were in the root folders (`Altium/`, `PDF/`, `Manufacturing/`, `STEP/`, `3D/`); they moved to `V1b-IndB1/`, and links to the old paths no longer work.

Each revision folder contains:

- `Schematic/`: schematic PDF (for V1a, both revisions A and A1);
- `BOM/`: bill of materials;
- `Assembly/`: assembly drawing;
- `3D/`: 3D PDF of the board;
- `Manufacturing/` (V1a and V1b): Gerber, NC drill and pick and place files, exported from Altium;
- `Pick and Place/` (V1c only): component positions, exported from Altium;
- `STEP/` (V1b and V1c): STEP 3D model of the assembled board;
- `Altium/` (V1b only): Altium sources of the board.

STEP 3D models of the assembled board:

- C: [`V1c-IndC/STEP/STE01-Carte_Education-VerC.step`](V1c-IndC/STEP/STE01-Carte_Education-VerC.step), delivered by the board designer on 2025-09-12 (exported through Autodesk Translation Framework). It has the BME280 and none of the WSEN or APDS-9960 sensors.
- B1: [`V1b-IndB1/STEP/STeaMi-VerB1.step`](V1b-IndB1/STEP/STeaMi-VerB1.step) is not an original design file: the Altium B1 sources were converted to a KiCad project with KiCad, and the model was exported from KiCad (Pcbnew) on 2026-10-23, as its header says. The KiCad project itself is not published. It has the WSEN-PADS, WSEN-HIDS and APDS-9960 sensors of the V1b. Check any dimension against the Altium sources or the assembly drawing.

For revision C, the schematic is the 2025-07-17 export; an export dated 2025-09-22, with the same content and a slightly different layout, is not included. The Gerber and Altium sources of revision C are not published yet.

## Repository Contents
- **Electronics Design Files:** Schematics, PCB layout files, and BOM.
- **Mechanical Design Files:** CAD models for the enclosure and mounting options.

## Getting Started
1. Clone this repository:
   ```bash
   git clone https://github.com/steamicc/steami-reference-design.git
   ```
2. Review the documentation folder for setup instructions.
3. Open the design files using your preferred CAD and PCB design tools.

## Funding

The development of this project was funded as part of the I-NOVMICRO #2 project.

> Opération soutenue par l'État dans le cadre de l'AMI Compétences et Métiers d'Avenir du Programme France 2030, opéré par la Caisse des Dépôts, avec le soutien de la Région Sud.

_Operation supported by the French State under the AMI Compétences et Métiers d'Avenir (Skills and Jobs of the Future) call of the France 2030 programme, operated by the Caisse des Dépôts, with the support of the Région Sud._

<p>
  <img src="https://raw.githubusercontent.com/steamicc/assets/main/financeurs/france-2030.png" alt="France 2030" height="80">
  <img src="https://raw.githubusercontent.com/steamicc/assets/main/financeurs/banque-des-territoires-caisse-des-depots.png" alt="Banque des Territoires – Caisse des Dépôts" height="80">
  <img src="https://raw.githubusercontent.com/steamicc/assets/main/financeurs/region-sud.png" alt="Région Sud" height="80">
  <img src="https://raw.githubusercontent.com/steamicc/assets/main/financeurs/campus-excellence-industrie-du-futur.png" alt="Campus d'excellence Industrie du Futur Sud" height="80">
</p>

## License
All resources in this repository are released under the GNU General Public License v3.0 or later (`GPL-3.0-or-later`), like the STeaMi libraries, and are protected under the stewardship of the **STeaMi Foundation**. See the `LICENSE` file for the full text.

Versions published before this change were released under the BSD 2-Clause License; copies taken from them keep that license.

## Contributions
We welcome contributions to enhance the STeaMi board. Whether you’re fixing a bug, adding a feature, or improving documentation, feel free to submit a pull request.

## Resources
- [STeaMi Official Website](https://www.steami.cc/)

## Support
If you have any questions or need assistance, please open an issue in this repository or contact us via [STeaMi contact mail](mailto:contact@steami.cc).

---

Thank you for supporting STeaMi and STEAM education!

