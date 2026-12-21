"""Append-only HDF5 writer for BODY-18 skeleton-only sessions."""
from datetime import datetime, timezone
from pathlib import Path
import h5py
import numpy as np

BODY18_NAMES = [
    "Nose", "Neck", "RShoulder", "RElbow", "RWrist",
    "LShoulder", "LElbow", "LWrist", "RHip", "RKnee",
    "RAnkle", "LHip", "LKnee", "LAnkle", "REye",
    "LEye", "REar", "LEar",
]


class HDF5SkeletonWriter:
    def __init__(self, output_path, activity, subject, camera,
                 model_name="RTMLib RTMPose (ONNX Runtime)", fps_target=30):
        self.output_path = Path(output_path)
        self.output_path.parent.mkdir(parents=True, exist_ok=True)
        self.file = h5py.File(self.output_path, "w")
        attrs = self.file.attrs
        attrs["schema_version"] = "2.0"
        attrs["skeleton_format"] = "OpenPose BODY-18"
        attrs["keypoint_names"] = np.asarray(BODY18_NAMES, dtype=h5py.string_dtype("utf-8"))
        attrs["coordinate_convention"] = "normalized x,y in [0,1]; confidence in [0,1]"
        attrs["activity"] = str(activity)
        attrs["subject_id"] = str(subject)
        attrs["camera_index"] = int(camera)
        attrs["model"] = model_name
        attrs["pose_mode"] = "lightweight"
        attrs["fps_target"] = int(fps_target)
        attrs["created_at_utc"] = datetime.now(timezone.utc).isoformat()
        attrs["image_storage"] = "disabled; skeleton-only dataset"

        self.keypoints = self.file.create_dataset(
            "keypoints", (0, 18, 3), maxshape=(None, 18, 3),
            chunks=(64, 18, 3), dtype="float32", compression="gzip", compression_opts=4)
        self.keypoints_pixel = self.file.create_dataset(
            "keypoints_pixel", (0, 18, 3), maxshape=(None, 18, 3),
            chunks=(64, 18, 3), dtype="float32", compression="gzip", compression_opts=4)
        self.timestamps_unix = self.file.create_dataset(
            "timestamps_unix", (0,), maxshape=(None,), chunks=(256,), dtype="float64")
        self.timestamps_monotonic = self.file.create_dataset(
            "timestamps_monotonic", (0,), maxshape=(None,), chunks=(256,), dtype="float64")
        self.timestamps_unix_ns = self.file.create_dataset(
            "timestamps_unix_ns", (0,), maxshape=(None,), chunks=(256,), dtype="int64")
        self.timestamps_monotonic_ns = self.file.create_dataset(
            "timestamps_monotonic_ns", (0,), maxshape=(None,), chunks=(256,), dtype="int64")
        self.frame_id = self.file.create_dataset(
            "frame_id", (0,), maxshape=(None,), chunks=(256,), dtype="int64")
        self.image_size = self.file.create_dataset(
            "image_size", (0, 2), maxshape=(None, 2), chunks=(256, 2), dtype="int32")
        self.count = 0

    def append(self, normalized, pixel, unix_ns, monotonic_ns, frame_id, width, height):
        i = self.count
        for ds in (self.keypoints, self.keypoints_pixel):
            ds.resize(i + 1, axis=0)
        for ds in (self.timestamps_unix, self.timestamps_monotonic,
                   self.timestamps_unix_ns, self.timestamps_monotonic_ns,
                   self.frame_id):
            ds.resize(i + 1, axis=0)
        self.image_size.resize(i + 1, axis=0)

        self.keypoints[i] = normalized
        self.keypoints_pixel[i] = pixel
        self.timestamps_unix_ns[i] = int(unix_ns)
        self.timestamps_monotonic_ns[i] = int(monotonic_ns)
        self.timestamps_unix[i] = int(unix_ns) / 1e9
        self.timestamps_monotonic[i] = int(monotonic_ns) / 1e9
        self.frame_id[i] = int(frame_id)
        self.image_size[i] = (int(width), int(height))
        self.count += 1
        if self.count % 30 == 0:
            self.file.flush()

    def close(self):
        if self.file is not None:
            self.file.attrs["num_frames"] = self.count
            self.file.flush()
            self.file.close()
            self.file = None
