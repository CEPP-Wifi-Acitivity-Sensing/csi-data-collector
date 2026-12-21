# module-code
Each of the modules are for an ESP32s3 board

## Uploading Code onto the board
1. Open the module in the workspace
2. Locate ESP-IDF extension on VScode
3. Select the current workspace
4. Select ESP-IDF version
5. Select Flash Method : `UART`
6. Select Port and Monitor Port
    - If undetected
         - Port is fucked
         - The current USB-C cable doesn't support data transfer
7. Set Espressif Device Target (IDF Target) : `ESP32` > `ESP32s3 chip (via ESP-PROG)`
8. Build and Flash