"""Webcam preview, RTMLib pose inference, BODY-18 conversion and HDF5 capture."""
import time
from datetime import datetime
from pathlib import Path
import cv2

from .pose_estimator import PoseEstimator
from .skeleton_mapper import coco17_to_body18
from .dataset_writer import HDF5SkeletonWriter

SKELETON_EDGES = [
    (0, 1), (1, 2), (2, 3), (3, 4), (1, 5), (5, 6), (6, 7),
    (1, 8), (8, 9), (9, 10), (1, 11), (11, 12), (12, 13),
    (0, 14), (14, 16), (0, 15), (15, 17),
]


def draw_skeleton(frame, body18, threshold=0.25):
    h, w = frame.shape[:2]
    for a, b in SKELETON_EDGES:
        if body18[a, 2] >= threshold and body18[b, 2] >= threshold:
            pa = (int(body18[a, 0] * w), int(body18[a, 1] * h))
            pb = (int(body18[b, 0] * w), int(body18[b, 1] * h))
            cv2.line(frame, pa, pb, (0, 220, 0), 2, cv2.LINE_AA)
    for x, y, conf in body18:
        if conf >= threshold:
            cv2.circle(frame, (int(x * w), int(y * h)), 4, (0, 80, 255), -1, cv2.LINE_AA)
    return frame


def run_collector(camera=0, activity="unspecified", subject="subject_01",
                  device="cuda", width=640, height=480, output_dir="dataset/sessions",
                  fps_target=30, det_frequency=5):
    print("[INFO] Initializing RTMLib RTMPose (lightweight / ONNX Runtime)...")
    estimator = PoseEstimator(device=device, mode="lightweight", det_frequency=det_frequency)

    cap = cv2.VideoCapture(camera, cv2.CAP_DSHOW)
    if not cap.isOpened():
        cap = cv2.VideoCapture(camera)
    if not cap.isOpened():
        raise RuntimeError(f"Cannot open webcam index {camera}")

    cap.set(cv2.CAP_PROP_FRAME_WIDTH, width)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, height)
    cap.set(cv2.CAP_PROP_FPS, fps_target)
    cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
    actual_w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    actual_h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    camera_fps = cap.get(cv2.CAP_PROP_FPS)
    print(f"[INFO] Camera: {actual_w}x{actual_h}, reported FPS={camera_fps:.1f}")
    print("[INFO] R = start/pause recording | Q = finish session")

    session_id = datetime.now().strftime("%Y%m%d_%H%M%S")
    safe_subject = "".join(c for c in subject if c.isalnum() or c in "-_ ").strip().replace(" ", "_")
    safe_activity = "".join(c for c in activity if c.isalnum() or c in "-_ ").strip().replace(" ", "_")
    output_path = Path(output_dir) / safe_subject / safe_activity / f"{session_id}.h5"
    writer = HDF5SkeletonWriter(output_path, activity, subject, camera, fps_target=fps_target)

    recording = False  # Explicitly start paused; press R when subject is ready.
    camera_frame_id = 0
    last_valid_body = None
    prev_time = time.perf_counter()
    fps_smooth = 0.0
    infer_ms_smooth = 0.0

    try:
        while True:
            ok, frame = cap.read()
            if not ok:
                print("[WARN] Failed to read webcam frame.")
                break

            # Timestamp immediately after frame acquisition, before inference.
            unix_ns = time.time_ns()
            monotonic_ns = time.monotonic_ns()
            t0 = time.perf_counter()
            prediction = estimator.predict(frame)
            infer_ms = (time.perf_counter() - t0) * 1000.0
            infer_ms_smooth = infer_ms if infer_ms_smooth == 0 else 0.9 * infer_ms_smooth + 0.1 * infer_ms

            display = frame.copy()
            if prediction is not None:
                coco_kp, coco_scores = prediction
                normalized, pixel = coco17_to_body18(
                    coco_kp, coco_scores, frame.shape[1], frame.shape[0])
                last_valid_body = normalized
                display = draw_skeleton(display, normalized)
                if recording:
                    writer.append(normalized, pixel, unix_ns, monotonic_ns,
                                  camera_frame_id, frame.shape[1], frame.shape[0])

            now = time.perf_counter()
            instant_fps = 1.0 / max(now - prev_time, 1e-9)
            fps_smooth = instant_fps if fps_smooth == 0 else 0.9 * fps_smooth + 0.1 * instant_fps
            prev_time = now

            state = "RECORDING" if recording else "PAUSED - press R"
            color = (0, 0, 255) if recording else (0, 200, 255)
            cv2.putText(display, f"{state} | {activity} | saved: {writer.count}",
                        (10, 28), cv2.FONT_HERSHEY_SIMPLEX, 0.58, color, 2)
            cv2.putText(display, f"FPS: {fps_smooth:.1f} | Inference: {infer_ms_smooth:.1f} ms",
                        (10, 55), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (0, 255, 0), 2)
            cv2.putText(display, "R: record/pause  Q: finish", (10, 80),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)
            cv2.imshow("RTMPose BODY-18 Skeleton Collector", display)
            key = cv2.waitKey(1) & 0xFF
            if key == ord("q"):
                break
            elif key == ord("r"):
                recording = not recording
                print(f"[INFO] Recording {'ON' if recording else 'OFF'}; saved frames={writer.count}")

            camera_frame_id += 1
    finally:
        cap.release()
        cv2.destroyAllWindows()
        writer.close()

    print(f"[DONE] Saved {writer.count} skeleton frames to: {output_path}")
    print("[INFO] RGB frames were not saved. HDF5 contains BODY-18 keypoints and timestamps only.")
