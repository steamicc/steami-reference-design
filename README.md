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

The board has gone through several revisions (the "Ind." field of the schematic title block). Only the **V1c** board (revision C) is deployed.

| Board | Revision | Date | Changes (from the title block) | Files |
|---|---|---|---|---|
| V1a | A | 2021-08-19 | Creation | [`V1a-IndA/`](V1a-IndA/) |
| V1a | A1 | 2022-02-02 | Update Power JACDAC | [`V1a-IndA/`](V1a-IndA/) |
| — | B | 2024-02-06 | Update I2C1, USART1, RST, SPI1 | no file set |
| V1b | B1 | 2024-06-27 | R14 R15 4.7K, add R110 | root folders: `Altium/`, `PDF/`, `Manufacturing/`, `STEP/`, `3D/` |
| V1c | C | 2025-07-17 | Update Display, J4, J3, USB-C | [`V1c-IndC/`](V1c-IndC/) |

The root folders hold the revision B1 (V1b) design, as first published; they are kept in place because other projects link to them.

Each revision folder contains:

- `Schematic/`: schematic PDF (for V1a, both revisions A and A1);
- `BOM/`: bill of materials;
- `Assembly/`: assembly drawing;
- `3D/`: 3D PDF of the board;
- `Pick and Place/` (V1c only): component positions, exported from Altium.

For revision C, the schematic is the 2025-07-17 export; an export dated 2025-09-22, with the same content and a slightly different layout, is not included.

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

