"""Convert MMPose COCO-17 keypoints to OpenPose BODY-18 order."""
import numpy as np

# COCO-17:
# 0 nose, 1 left_eye, 2 right_eye, 3 left_ear, 4 right_ear,
# 5 left_shoulder, 6 right_shoulder, 7 left_elbow, 8 right_elbow,
# 9 left_wrist, 10 right_wrist, 11 left_hip, 12 right_hip,
# 13 left_knee, 14 right_knee, 15 left_ankle, 16 right_ankle.

BODY18_NAMES = [
    "Nose", "Neck", "RShoulder", "RElbow", "RWrist",
    "LShoulder", "LElbow", "LWrist", "RHip", "RKnee",
    "RAnkle", "LHip", "LKnee", "LAnkle", "REye",
    "LEye", "REar", "LEar",
]

# BODY-18 index -> COCO-17 index. Neck is derived separately.
BODY18_TO_COCO17 = {
    0: 0,
    2: 6, 3: 8, 4: 10,
    5: 5, 6: 7, 7: 9,
    8: 12, 9: 14, 10: 16,
    11: 11, 12: 13, 13: 15,
    14: 2, 15: 1, 16: 4, 17: 3,
}

def coco17_to_body18(keypoints, scores, image_width, image_height):
    """Return (normalized, pixel), each float32 [18,3] as x,y,confidence."""
    kp = np.asarray(keypoints, dtype=np.float32)
    sc = np.asarray(scores, dtype=np.float32).reshape(-1)

    if kp.shape != (17, 2) or sc.shape[0] != 17:
        raise ValueError(f"Expected COCO-17 shapes (17,2) and (17,), got {kp.shape}, {sc.shape}")

    body = np.zeros((18, 3), dtype=np.float32)
    for body_idx, coco_idx in BODY18_TO_COCO17.items():
        body[body_idx, :2] = kp[coco_idx]
        body[body_idx, 2] = sc[coco_idx]

    # Neck = midpoint between left and right shoulders.
    left_shoulder = kp[5]
    right_shoulder = kp[6]
    body[1, :2] = (left_shoulder + right_shoulder) / 2.0
    body[1, 2] = min(float(sc[5]), float(sc[6]))

    pixel = body.copy()
    normalized = body.copy()
    w = max(int(image_width), 1)
    h = max(int(image_height), 1)
    normalized[:, 0] /= w
    normalized[:, 1] /= h
    normalized[:, 0] = np.clip(normalized[:, 0], 0.0, 1.0)
    normalized[:, 1] = np.clip(normalized[:, 1], 0.0, 1.0)
    return normalized, pixel
