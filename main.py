import argparse
from src.collector import run_collector


def parse_args():
    p = argparse.ArgumentParser(description="RTMLib RTMPose BODY-18 skeleton-only collector")
    p.add_argument("--camera", type=int, default=0)
    p.add_argument("--activity", type=str, required=True, help="e.g. walking, standing, sitting")
    p.add_argument("--subject", type=str, default="subject_01")
    p.add_argument("--device", type=str, default="cuda", help="cuda or cpu")
    p.add_argument("--width", type=int, default=640)
    p.add_argument("--height", type=int, default=480)
    p.add_argument("--fps", type=int, default=30)
    p.add_argument("--det-frequency", type=int, default=5)
    p.add_argument("--output-dir", type=str, default="dataset/sessions")
    return p.parse_args()


if __name__ == "__main__":
    args = parse_args()
    run_collector(camera=args.camera, activity=args.activity, subject=args.subject,
                  device=args.device, width=args.width, height=args.height,
                  output_dir=args.output_dir, fps_target=args.fps,
                  det_frequency=args.det_frequency)
