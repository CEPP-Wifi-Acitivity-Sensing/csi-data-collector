"""RTMLib RTMPose wrapper. No MMPose/MMCV dependency."""
import numpy as np
from rtmlib import Body, PoseTracker


class PoseEstimator:
    def __init__(self, device="cuda", mode="lightweight", det_frequency=5):
        # Keep the same RTMLib + ONNX Runtime path used by the successful webcam test.
        self.pose_tracker = PoseTracker(
            Body,
            det_frequency=det_frequency,
            tracking=True,
            mode=mode,
            backend="onnxruntime",
            device=device,
            to_openpose=False,
        )
        self.device = device
        self.mode = mode

    def predict(self, frame):
        """Return the highest-confidence COCO-17 person as (keypoints[17,2], scores[17])."""
        keypoints, scores = self.pose_tracker(frame)
        keypoints = np.asarray(keypoints, dtype=np.float32)
        scores = np.asarray(scores, dtype=np.float32)

        if keypoints.size == 0 or scores.size == 0:
            return None

        # RTMLib commonly returns [people, 17, 2] and [people, 17].
        if keypoints.ndim == 2:
            keypoints = keypoints[None, ...]
        if scores.ndim == 1:
            scores = scores[None, ...]

        if keypoints.ndim != 3 or keypoints.shape[1:] != (17, 2):
            raise RuntimeError(f"Expected keypoints [people,17,2], got {keypoints.shape}")
        if scores.ndim != 2 or scores.shape[1] != 17:
            raise RuntimeError(f"Expected scores [people,17], got {scores.shape}")

        n = min(len(keypoints), len(scores))
        if n == 0:
            return None
        person_scores = scores[:n]
        # Prefer the person with the highest mean keypoint confidence.
        best_idx = int(np.argmax(np.mean(person_scores, axis=1)))
        return keypoints[best_idx], person_scores[best_idx]
