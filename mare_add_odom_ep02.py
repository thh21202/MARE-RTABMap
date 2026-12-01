from pathlib import Path
from bisect import bisect_left
from itertools import groupby
from copy import deepcopy

import rosbag2_py as bag
from rclpy.serialization import (
    serialize_message, deserialize_message
)
from nav_msgs.msg import Odometry
from sensor_msgs.msg import Image
from geometry_msgs.msg import TransformStamped
from tf2_msgs.msg import TFMessage

ROOT = Path("/workspace/mare_dataset")
OUTPUT = ROOT / "mare_ep02_assisted"

def open_bag(path, storage):
    reader = bag.SequentialReader()
    reader.open(
        bag.StorageOptions(uri=str(path), storage_id=storage),
        bag.ConverterOptions("cdr", "cdr")
    )
    return reader

def messages(reader):
    while reader.has_next():
        yield reader.read_next()

def stamp_ns(stamp):
    return stamp.sec * 10**9 + stamp.nanosec

# Read original rover odometry and camera transforms
reader = open_bag(
    ROOT / "bags/map_007_ep02.mcap", "mcap"
)

odoms = []
static_tf = None

for topic, data, timestamp in messages(reader):
    if topic == "/odom":
        msg = deserialize_message(data, Odometry)
        odoms.append((stamp_ns(msg.header.stamp), msg))
    elif topic == "/tf_static":
        static_tf = data

if not odoms or static_tf is None:
    raise RuntimeError("Missing odometry or static TF")

odoms.sort(key=lambda item: item[0])
times = [item[0] for item in odoms]

print("Odometry messages:", len(odoms))
print("Odometry frames:",
      odoms[0][1].header.frame_id,
      odoms[0][1].child_frame_id)

# Read converted RGB-D recording
reader = open_bag(ROOT / "mare_ep02_rgbd", "sqlite3")

writer = bag.SequentialWriter()
writer.open(
    bag.StorageOptions(
        uri=str(OUTPUT), storage_id="sqlite3"
    ),
    bag.ConverterOptions("cdr", "cdr")
)

topics = {
    "/mare/rgb/image_raw": "sensor_msgs/msg/Image",
    "/mare/depth/image_raw": "sensor_msgs/msg/Image",
    "/mare/rgb/camera_info": "sensor_msgs/msg/CameraInfo",
    "/odom": "nav_msgs/msg/Odometry",
    "/tf": "tf2_msgs/msg/TFMessage",
    "/tf_static": "tf2_msgs/msg/TFMessage"
}

for name, msg_type in topics.items():
    writer.create_topic(bag.TopicMetadata(
        name=name,
        type=msg_type,
        serialization_format="cdr"
    ))

count = 0
skipped = 0

# Match every RGB-D frame to the closest rover pose
for _, group in groupby(messages(reader), key=lambda x: x[2]):

    frame = list(group)
    rgb = next(
        (data for topic, data, _ in frame
         if topic == "/mare/rgb/image_raw"), None
    )

    if rgb is None:
        continue

    image = deserialize_message(rgb, Image)
    stamp = image.header.stamp
    t = stamp_ns(stamp)

    i = bisect_left(times, t)
    candidates = [
        j for j in (i - 1, i)
        if 0 <= j < len(times)
    ]
    j = min(candidates, key=lambda j: abs(times[j] - t))

    # Reject frames without nearby odometry
    if abs(times[j] - t) > 150_000_000:
        skipped += 1
        continue

    odom = deepcopy(odoms[j][1])
    odom.header.stamp = stamp

    if count == 0:
        writer.write("/tf_static", static_tf, t - 10**9)

    # Generate matching dynamic TF
    tf = TransformStamped()
    tf.header = odom.header
    tf.child_frame_id = odom.child_frame_id

    p = odom.pose.pose.position
    tf.transform.translation.x = p.x
    tf.transform.translation.y = p.y
    tf.transform.translation.z = p.z
    tf.transform.rotation = odom.pose.pose.orientation

    writer.write(
        "/tf",
        serialize_message(TFMessage(transforms=[tf])),
        t - 100_000_000
    )

    writer.write(
        "/odom",
        serialize_message(odom),
        t - 100_000_000
    )

    for topic, data, _ in frame:
        writer.write(topic, data, t)

    count += 1

del writer

print("Converted frames:", count)
print("Skipped frames:", skipped)
print("Saved to:", OUTPUT)
