
#!/bin/bash

# Select episode
case "${1:-1}" in
    1) EP="00" ;;
    2) EP="01" ;;
    3) EP="02" ;;
    *) echo "Usage: rtab [1|2|3]"; exit 1 ;;
esac

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$SCRIPT_DIR/mare_dataset"
BAG="$ROOT/mare_ep${EP}_assisted"
DB="$ROOT/results/mare_ep${EP}_$(date +%Y%m%d_%H%M%S).db"
QOS="$ROOT/qos.yaml"

# ROS environment
source /opt/ros/humble/setup.bash

# Enable GUI through VcXsrv
export DISPLAY="${DISPLAY:-host.docker.internal:0.0}"
export QT_X11_NO_MITSHM=1

mkdir -p "$ROOT/results"

# Check if converted rosbag exists
if [ ! -f "$BAG/metadata.yaml" ]; then
    echo "ERROR: Converted rosbag not found:"
    echo "$BAG"
    echo "Convert this episode before playing it."
    exit 1
fi

# Automatically detect camera topics from bag metadata
mapfile -t TOPICS < <(/usr/bin/python3 - "$BAG/metadata.yaml" <<'PY'
import sys
import yaml

with open(sys.argv[1]) as f:
    data = yaml.safe_load(f)

topics = [
    x["topic_metadata"]
    for x in data["rosbag2_bagfile_information"]
                 ["topics_with_message_count"]
]

images = [
    t["name"] for t in topics
    if t["type"] == "sensor_msgs/msg/Image"
]

rgb = [t for t in images if "depth" not in t.lower()]
depth = [t for t in images if "depth" in t.lower()]
info = [
    t["name"] for t in topics
    if t["type"] == "sensor_msgs/msg/CameraInfo"
]

if len(rgb) == len(depth) == len(info) == 1:
    print(rgb[0])
    print(depth[0])
    print(info[0])
PY
)

if [ "${#TOPICS[@]}" -ne 3 ]; then
    echo "Could not identify unique RGB-D camera topics."
    ros2 bag info "$BAG"
    exit 1
fi

# QoS configuration for static transforms
cat > "$QOS" <<EOF
/tf_static:
  reliability: reliable
  durability: transient_local
  history: keep_last
  depth: 100
EOF

echo "=============================="
echo "Starting MARE episode $EP"
echo "Bag: $BAG"
echo "Database: $DB"
echo "RGB: ${TOPICS[0]}"
echo "Depth: ${TOPICS[1]}"
echo "=============================="

# Launch RTAB-Map
ros2 launch rtabmap_launch rtabmap.launch.py \
    use_sim_time:=true \
    frame_id:=base_link \
    rgb_topic:="${TOPICS[0]}" \
    depth_topic:="${TOPICS[1]}" \
    camera_info_topic:="${TOPICS[2]}" \
    visual_odometry:=false \
    odom_topic:=/odom \
    approx_sync:=true \
    rtabmap_viz:=true \
    database_path:="$DB" &

RTAB_PID=$!

# Launch Foxglove if installed
if ros2 pkg prefix foxglove_bridge >/dev/null 2>&1; then
    ros2 run foxglove_bridge foxglove_bridge &
    FOX_PID=$!
fi

# Gracefully shut down and save database
cleanup() {
    echo "Stopping RTAB-Map..."

    kill -INT "$RTAB_PID" 2>/dev/null
    wait "$RTAB_PID" 2>/dev/null

    if [ -n "${FOX_PID:-}" ]; then
        kill -TERM "$FOX_PID" 2>/dev/null
        wait "$FOX_PID" 2>/dev/null
    fi

    echo "Database location: $DB"
}

trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

# Give nodes time to initialize
sleep 5

if ! kill -0 "$RTAB_PID" 2>/dev/null; then
    echo "RTAB-Map failed to start."
    exit 1
fi

# Play selected episode
ros2 bag play "$BAG" \
    --clock \
    --rate 1.0 \
    --qos-profile-overrides-path "$QOS"

sleep 3
