# CSI Receiver Node

Flash this project onto each ESP32 that should collect CSI. The node still
listens for the CSI source configured in `app_main.c`, but sends each CSI frame
to `csi_central` over ESP-NOW instead of printing it over USB serial.

All receiver nodes and the central device must use the same Wi-Fi channel
(currently channel 11). Receiver nodes keep their factory Wi-Fi MAC addresses,
so `node_mac` in the central serial output identifies each one.

Build and flash with the ESP-IDF extension from this directory. Select the same
chip target used by your CSI source and central device before building.
