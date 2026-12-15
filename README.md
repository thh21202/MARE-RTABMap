# Evaluation of RTAB-Map's Performance on Lunar Surfaces

CS 4391 — Computer Vision | Group 9

## 1. Project overview

This project evaluates RTAB-Map's ability to reconstruct simulated lunar terrain containing rocks, craters, repetitive visual features, and challenging illumination. We use prerecorded RGB-D observations, camera calibration, and simulator-derived odometry from the MARE dataset instead of running a simulator locally.

Three episodes from terrain `map_007` were used for mapping trials: `map_007_ep00`, `map_007_ep01`, and `map_007_ep02`. Episode 02 was selected for the detailed terrain evaluation. The reconstructed point cloud is compared with the dataset's ground-truth Digital Elevation Model (DEM).

## 2. Dataset

- MARE dataset: https://huggingface.co/datasets/raulcastar/mare-lunar-rover-dataset
- Dataset paper: https://arxiv.org/abs/2610.28465
- License: CC BY 4.0

The experiment uses the central RGB camera images, depth measurements in meters, camera intrinsics, timestamps, and rover odometry. The conversion scripts transform the original recordings into ROS 2 messages and store them in ROS bags. The full MARE dataset and generated ROS bags are not required in the source-code archive; they can be obtained or regenerated separately.

## 3. Dependencies

The experiment was developed using:

- ROS 2 Humble in a Linux Docker/VS Code devcontainer
- RTAB-Map and `rtabmap_ros`
- Python 3, NumPy, OpenCV, `rclpy`, and `rosbag2_py`
- RTAB-Map visualization and export tools

The original Windows host used Docker Desktop, WSL2, and VcXsrv for GUI visualization. When using that configuration, the following display settings may be needed:

```bash
export DISPLAY=host.docker.internal:0.0
export QT_X11_NO_MITSHM=1
```

Other host configurations may require different display settings.

## 4. Source files

| File | Purpose |
|---|---|
| `mare_to_rosbag.py` | Converts episode 00 RGB-D recordings and camera calibration into a ROS bag. |
| `mare_to_rosbag_ep01.py` | RGB-D conversion for episode 01. |
| `mare_to_rosbag_ep02.py` | RGB-D conversion for episode 02. |
| `mare_add_odom.py` | Adds MARE odometry and transforms to the episode 00 ROS bag. |
| `mare_add_odom_ep01.py` | Odometry integration for episode 01. |
| `mare_add_odom_ep02.py` | Odometry integration for episode 02. |
| `mare_start.sh` | Launches RTAB-Map and plays the selected episode's ROS bag. |
| `visualization.py` | Supporting visualization script. |
| `map_007_elevationMap.npy` | Ground-truth terrain elevation data used as a mapping reference. |

The scripts were developed with `/workspace` as the repository root. Restore the following data layout or modify the hard-coded paths in the scripts to match your local environment:

```text
/workspace/
  mare_start.sh
  mare_to_rosbag*.py
  mare_add_odom*.py
  mare_dataset/
    extracted/ep00/
    extracted/ep01/
    extracted/ep02/
    bags/
    episodes/
    maps/
    qos.yaml
```

Keep the QoS configuration and any other files referenced by `mare_start.sh` at their expected paths. The source scripts are authoritative for exact filenames and directories. The provided DEM may need to be placed in the directory expected by the evaluation or visualization script.

## 5. Prepare ROS bags

Download the relevant test shards, original episode MCAP recordings, and episode metadata from MARE. Extract the corresponding samples into the episode directories above. Check the converter paths before executing.

Inside the ROS 2 environment:

```bash
cd /workspace
source /opt/ros/humble/setup.bash

# Episode 00
/usr/bin/python3 mare_to_rosbag.py
/usr/bin/python3 mare_add_odom.py

# Episode 01
/usr/bin/python3 mare_to_rosbag_ep01.py
/usr/bin/python3 mare_add_odom_ep01.py

# Episode 02
/usr/bin/python3 mare_to_rosbag_ep02.py
/usr/bin/python3 mare_add_odom_ep02.py
```

Only run the conversion commands for the desired episodes. The conversion publishes RGB images, depth images, and camera calibration through the following ROS 2 topics during playback:

- `/mare/rgb/image_raw`
- `/mare/depth/image_raw`
- `/mare/rgb/camera_info`

The assisted bags additionally contain odometry and transforms. If the prepared `MARE-assisted-bags.tar` archive is available separately, it can be extracted at `/workspace` instead of regenerating the bags.

## 6. Run RTAB-Map

```bash
cd /workspace
source /opt/ros/humble/setup.bash
bash mare_start.sh 1  # map_007_ep00
# OR bash mare_start.sh 2  # map_007_ep01
# OR bash mare_start.sh 3  # map_007_ep02
```

Run one episode at a time. The assisted mapping configuration uses external odometry (`/odom`) rather than RTAB-Map's internal visual odometry. RTAB-Map reconstructs the terrain from the supplied RGB-D observations and camera parameters, and stores its mapping output in a `.db` database.

## 7. Export mapping results

After playback finishes, stop RTAB-Map gracefully and locate the resulting database under `mare_dataset/results/`. Copy the database before exporting. The following command was documented for exporting the point cloud and pose information:

```bash
rtabmap-export --cloud --poses --poses_format 10 --opt 2 rtabmap.db
```

Replace `rtabmap.db` with the path to the copied database. The command exports a 3D point cloud (`.ply`) and pose information (`.txt`). Export options may differ by RTAB-Map version; consult `rtabmap-export --help` if necessary.

## 8. Evaluation and limitations

The final evaluation compares the reconstructed point cloud from episode `map_007_ep02` against MARE's ground-truth DEM. Point-to-plane ICP is used for alignment, and reconstruction quality is assessed using point-to-plane RMSE, elevation RMSE, Chamfer distance, terrain coverage, and spatial error heatmaps. See the project report for the evaluation procedure, results, and interpretation.

RTAB-Map's RGB-D visual odometry initially experienced tracking failures. To enable mapping, the final experiment supplied simulator-derived odometry and disabled internal visual odometry. As a result, the experiment evaluates terrain reconstruction with assisted localization, not independent visual odometry or standalone localization accuracy. The individual effects of lighting and repetitive terrain were not quantitatively isolated.

The DEM represents terrain elevation on a grid and may not capture all fine-scale surface geometry. Evaluation metrics should be interpreted with that limitation and the applied alignment in mind.
