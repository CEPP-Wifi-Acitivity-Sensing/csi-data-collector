# CSI Central Receiver

Flash this project to one ESP32 connected to the computer over USB. It receives
CSI frames from multiple `csi_recv` nodes over ESP-NOW and writes the CSI CSV
header and rows to USB serial at 921600 baud. Only this central board needs a
USB data connection to the computer; the sender and receiver nodes still need
power.

## Setup

1. Select the same ESP-IDF chip target for `csi_central`, `csi_recv`, and
   `csi_send` (the checked-in projects currently use `esp32s3`).
2. Flash `csi_send` to the CSI transmitter.
3. Flash `csi_recv` to every CSI receiver node.
4. Flash `csi_central` to the central board and connect it to the computer.
5. Capture from the central board's serial port at 921600 baud, for example:

   ```text
   python capture_csi.py --port COM3 --store csi_data.csv
   ```

All devices use Wi-Fi channel 11 by default. Change the channel consistently
in the three projects if needed. The serial CSV includes a `node_mac` column
so frames from different receiver nodes can be distinguished.

ESP-NOW broadcast is best-effort, and the central board's USB serial bandwidth
is shared by all nodes. If frames are dropped, reduce the CSI source send rate
in `csi_send/main/app_main.c` or use fewer receiver nodes.
