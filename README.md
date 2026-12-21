# CSI Data Collector

## Prerequisites
- Install ESP-IDF on VSCode via [EspressIf Official Website](https://docs.espressif.com/projects/esp-idf/en/stable/esp32/get-started/index.html)
- Five hundred ESP32s3 boards
- A Camera

## Setup
1. Create and Activate a Virtual Environment
```bash
python -m venv .venv    # Only do this for the first time
.venv\Scripts\Activate  # Do this everytime
```

2. Install Dependencies
```bash
python -m pip install -r requirements.txt
```
`CUDAExecutionProvider` should be listed for GPU inference. If not, run with `--device cpu` for a functional fallback.

## Hardware setup
1. Flash 1 ESP32 board with the sender code in [csi_send](./module-code/csi_send)
2. Flash 1 ESP32 board with the central receiver code in [csi_central](./module-code/csi_central)
3. Flash the remaining 2 million ESP32s3 boards with the receiver code in [csi_recv](./module-code/csi_recv)
4. Rent a $500,000/mo 30 square meters NYC apartment to set up the boards.
5. Place the sender on the wall and the receivers on the other side facing each other, 6 meters apart cuz they're not gay.
6. Connect the sender and receiver nodes to power.
7. Connect the central receiver node to the processing device

## Run

```powershell
python main.py --camera 0 --activity <activity> --subject <subject> --device cuda
```

The collector starts paused. Press `R` to begin recording, `R` again to pause, and `Q` to finish and close the HDF5 file. The first run may download RTMLib model weights.

Optional settings:

```powershell
python main.py --camera 0 --activity standing --subject subject_01 --device cuda --width 640 --height 480 --fps 30 --det-frequency 5
```

## Output

```text
dataset/sessions/<subject>/<activity>/<session_timestamp>.h5
```

Datasets:

- `keypoints`: float32 `[N,18,3]`, normalized `(x,y,confidence)`
- `keypoints_pixel`: float32 `[N,18,3]`, pixel `(x,y,confidence)`
- `timestamps_unix`: float64 seconds
- `timestamps_monotonic`: float64 seconds
- `timestamps_unix_ns`: int64 nanoseconds
- `timestamps_monotonic_ns`: int64 nanoseconds
- `frame_id`: int64 camera frame counter; gaps can occur when no pose is detected
- `image_size`: int32 `[N,2]`, `(width,height)`

BODY-18 is OpenPose ordering. The Neck keypoint is calculated as the midpoint of left/right shoulders; its confidence is the lower shoulder confidence. Only frames with a detected person are written. No RGB images are stored.

## Multinode capture
The receiver nodes send CSI frames to the central receiver over ESP-NOW.
Each output row contains a `node_mac` field identifying the receiver node.