
import json
from pathlib import Path

import cv2
import numpy as np
import rosbag2_py

from sensor_msgs.msg import Image, CameraInfo
from rclpy.serialization import serialize_message
from builtin_interfaces.msg import Time

ROOT = Path("/workspace/mare_dataset")
FRAMES = ROOT / "extracted/ep02"
OUTPUT = ROOT / "mare_ep02_rgbd"

# Load camera calibration
with open(ROOT / "episodes/map_007_ep02.json") as f:
    calibration = json.load(f)["camera_info"]["central"]

FRAME_ID = calibration["frame_id"]

# Create a new ROS 2 bag
writer = rosbag2_py.SequentialWriter()

writer.open(
    rosbag2_py.StorageOptions(
        uri=str(OUTPUT),
        storage_id="sqlite3"
    ),
    rosbag2_py.ConverterOptions("cdr", "cdr")
)

# Register ROS topics
topics = [
    ("/mare/rgb/image_raw", "sensor_msgs/msg/Image"),
    ("/mare/depth/image_raw", "sensor_msgs/msg/Image"),
    ("/mare/rgb/camera_info", "sensor_msgs/msg/CameraInfo")
]

for name, msg_type in topics:
    writer.create_topic(
        rosbag2_py.TopicMetadata(
            name=name,
            type=msg_type,
            serialization_format="cdr"
        )
    )

# Convert NumPy arrays to ROS Image messages
def make_image(array, encoding, stamp):
    array = np.ascontiguousarray(array)

    msg = Image()
    msg.header.stamp = stamp
    msg.header.frame_id = FRAME_ID
    msg.height = array.shape[0]
    msg.width = array.shape[1]
    msg.encoding = encoding
    msg.is_bigendian = 0
    msg.step = array.strides[0]
    msg.data = array.tobytes()

    return msg


count = 0

# Process each recorded frame
for path in sorted(FRAMES.glob("*.rgb_central.png")):

    prefix = path.name.replace(".rgb_central.png", "")

    with open(FRAMES / f"{prefix}.json") as f:
        metadata = json.load(f)

    # Preserve original simulation timestamp
    timestamp = round(metadata["stamp"] * 1e9)

    stamp = Time()
    stamp.sec = timestamp // 1_000_000_000
    stamp.nanosec = timestamp % 1_000_000_000

    # Load RGB and depth
    rgb = cv2.imread(str(path))

    depth = np.load(
        FRAMES / f"{prefix}.depth_m.npy"
    ).astype(np.float32)

    # Replace invalid depth values
    depth[~np.isfinite(depth)] = 0.0
    depth[depth <= 0] = 0.0

    if rgb is None or rgb.shape[:2] != depth.shape:
        raise ValueError(f"Invalid image pair: {prefix}")

    rgb_msg = make_image(rgb, "bgr8", stamp)
    depth_msg = make_image(depth, "32FC1", stamp)

    # Construct CameraInfo
    info = CameraInfo()
    info.header.stamp = stamp
    info.header.frame_id = FRAME_ID

    info.width = calibration["width"]
    info.height = calibration["height"]

    info.k = calibration["K"]
    info.p = calibration["P"]

    info.r = [
        1.0, 0.0, 0.0,
        0.0, 1.0, 0.0,
        0.0, 0.0, 1.0
    ]

    info.d = [0.0] * 5
    info.distortion_model = "plumb_bob"

    # Write synchronized messages
    writer.write(
        "/mare/rgb/image_raw",
        serialize_message(rgb_msg),
        timestamp
    )

    writer.write(
        "/mare/depth/image_raw",
        serialize_message(depth_msg),
        timestamp
    )

    writer.write(
        "/mare/rgb/camera_info",
        serialize_message(info),
        timestamp
    )

    count += 1

    if count % 10 == 0:
        print(f"Converted {count} frames")

del writer

print(f"Finished! Converted {count} frames.")
print(f"ROS bag saved to: {OUTPUT}")
