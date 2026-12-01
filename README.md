# Lunar Terrain SLAM with RTAB-Map and MARE

CS 4391 — Computer Vision | Group 9

## 1. Objective and current status

Evaluate RTAB-Map's localization and mapping performance on simulated lunar surfaces, including rocks and craters, challenging illumination, and repetitive terrain. The original proposal used NVIDIA Isaac Sim / OmniLRS. This alternative experiment uses the publicly available MARE dataset to avoid requiring a running simulator for reproduction. A 3D reconstruction has been demonstrated in RTAB-Map; quantitative accuracy has not yet been established.

**Important:** This README describes the earlier working setup and is a handoff template. Verify the actual local scripts, episode, bag, database, and configuration before publishing. Do not mix results from different episodes or Isaac Sim scenes.

## 2. Data source

- Dataset: https://huggingface.co/datasets/raulcastar/mare-lunar-rover-dataset
- Paper: https://arxiv.org/abs/2610.28465
- License: CC BY 4.0. Attribute the dataset authors and describe our conversion modifications.
- Selected terrain: `map_007` (test split), episodes `map_007_ep00`, `map_007_ep01`, `map_007_ep02`.
- Central RGB image, depth in meters, per-frame timestamps, camera intrinsics, rover poses and original sensor bags are available. Original MCAP bags do not include camera images or lidar; our scripts construct the RGB-D streams from the dataset samples.
- The reference DEM has 1 m cell spacing; it is not a dense centimeter-scale reference for rocks and crater edges. Use the original geometry if available, or a reference cloud back-projected from depth using the true camera poses and calibrated extrinsics, with that limitation stated.

## 3. Environment

The development environment is ROS 2 Humble in a Linux Docker/VS Code devcontainer (Windows host with WSL2 and Docker Desktop in the original setup). Use the team's existing ROS/RTAB-Map container configuration, or an equivalent environment with `rtabmap_ros`, Python ROS bag bindings, image conversion dependencies, and RTAB-Map desktop tools. A GUI requires a working display server. On the original Windows host, VcXsrv and these environment variables were used:

```bash
export DISPLAY=host.docker.internal:0.0
export QT_X11_NO_MITSHM=1
```

These display settings are host-specific; Linux or WSLg setups may differ. Check dependencies and record the installed ROS/RTAB-Map versions; this README does not claim a fresh install has been tested.

## 4. Repository and data layout

The existing scripts expect the `/workspace` layout. Place/restore the handoff files at that location in the container or update the paths in the scripts consistently. Proposed layout:

```text
/workspace/
  mare_start.sh
  mare_to_rosbag.py
  mare_add_odom.py
  mare_to_rosbag_ep01.py
  mare_to_rosbag_ep02.py
  mare_add_odom_ep01.py 
  mare_add_odom_ep02.py 
  mare_dataset/
    extracted/ep00/           # source episode samples
    extracted/ep01/
    extracted/ep02/
    bags/                     # original MARE MCAP recordings
    maps/                     # reference terrain metadata and DEMs
    episodes/                 # episode metadata and calibration
    qos.yaml                  # local playback QoS configuration (verify contents)
    mare_ep00_rgbd/            # converted ROS 2 bag
    mare_ep00_assisted/        # RGB-D + external odometry and TF
    mare_ep01_assisted/
    mare_ep02_assisted/
    results/                  # timestamped RTAB-Map databases
    handoff/                  # exported artifacts
```

Keep any QoS YAML referenced by `mare_start.sh` and any launch/configuration/dependency files alongside the scripts. The exact QoS filename and additional paths must be checked against the real script. Large bags, extracted samples and DBs may be delivered in a separate archive or through Git LFS; see the shared archive location supplied by the team. Do not commit access tokens or credentials.

## 5. Obtain or recreate ROS bags

The fastest option is to download the prepared `MARE-assisted-bags.tar` from the GitHub release or team file share, once uploaded. Extract it from the repository root (mounted at `/workspace` in the ROS container) with `tar -xf MARE-assisted-bags.tar`. It contains `mare_dataset/mare_ep00_assisted/`, `mare_dataset/mare_ep01_assisted/`, and `mare_dataset/mare_ep02_assisted/`, each with the complete ROS bag directory. If only evaluating existing exports, no bag replay is necessary. The raw `data/`, `extracted/`, and intermediate RGB-D bags are omitted from the handoff to reduce size; download or regenerate them if needed.

To rebuild instead, obtain the matching test shards, extract all samples for the selected episode, and download its original MCAP bag and metadata from the dataset. Inspect the local converter's hard-coded input/output paths before running. For ep00, the previous workflow was:

```bash
cd /workspace
source /opt/ros/humble/setup.bash
/usr/bin/python3 mare_to_rosbag.py
/usr/bin/python3 mare_add_odom.py
```

For ep01/ep02, use the existing episode-specific scripts if present. Earlier copies were generated by replacing `ep00` with the selected episode suffix in the two scripts; inspect the copies to ensure every path and metadata reference is correct before executing. Do not overwrite a known-good bag without a backup.

The RGB-D converter writes `/mare/rgb/image_raw`, `/mare/depth/image_raw`, and `/mare/rgb/camera_info` with frame timestamps. The assisted converter was designed to match original MARE `/odom` to RGB frame timestamps (maximum difference 0.15 s), generate the dynamic odometry TF, and preserve `/tf_static`. Inspect the actual converter and original topic semantics to verify these details.

```bash
ros2 bag info /workspace/mare_dataset/mare_ep00_assisted
```

## 6. Run RTAB-Map

In the ROS devcontainer:

```bash
cd /workspace
source /opt/ros/humble/setup.bash
bash mare_start.sh 1  # map_007_ep00
# OR bash mare_start.sh 2  # map_007_ep01
# OR bash mare_start.sh 3  # map_007_ep02
```

Run one episode at a time. The previous launcher used simulation time, `frame_id:=base_link`, `visual_odometry:=false`, `odom_topic:=/odom`, `approx_sync:=true`, `rtabmap_viz:=true`, a unique database path under `mare_dataset/results/`, and bag playback with `--clock --rate 1.0` and a QoS override file. The actual launcher is authoritative. If the script does not open successfully, inspect its paths and the ROS launch arguments before changing them.

Expected pipeline:

MARE RGB-D + calibration + external odometry/TF -> RTAB-Map pose graph and map -> database, point cloud, optimized poses, occupancy grid -> comparison with matched MARE reference.

**Methodological limitation:** The assisted configuration disables RTAB-Map's visual odometry and consumes the dataset's `/odom`. Verify whether this odometry is independent sensor-derived odometry or simulator truth. If it is truth-derived, the localization evaluation is not independent; label it as ground-truth-assisted mapping. Even if independently estimated, this is external-odometry-assisted SLAM, not standalone RGB-D visual odometry. Report this change from the proposal and distinguish baseline input odometry from optimized output. Do not claim independent localization accuracy without establishing the input provenance.

## 7. Export results

Finish the bag, stop the mapping node gracefully (Ctrl+C in its launch terminal), and keep the correct timestamped database. Do not delete or reset it. Copy the database before exporting; ensure it is fully closed first.

```bash
cd /workspace/mare_dataset
ls -lht results/
# Set this to the actual successful database file:
DB=/workspace/mare_dataset/results/REPLACE_WITH_ACTUAL_FILENAME.db
OUT=/workspace/mare_dataset/handoff
mkdir -p "$OUT"
cp -i "$DB" "$OUT/rtabmap.db"
cd "$OUT"
rtabmap-export --help > export_help.txt 2>&1
rtabmap-export --cloud --poses --poses_format 10 --opt 2 rtabmap.db
ls -lh
```

Check the installed executable's help if options differ. Format 10 exports robot poses in ROS coordinates as eight TUM-compatible columns (timestamp, x, y, z, qx, qy, qz, qw). Option 2 uses saved optimized poses when available, falling back to optimization otherwise. Record the selected setting. Locate the generated `.ply` and pose text file and name copies `reconstructed_map.ply` and `estimated_trajectory.txt` respectively. Preserve the original files. Use the same graph optimization and coordinate frame for all exports.

If supported by the installed version, `rtabmap-export --grid rtabmap.db` exports the occupancy grid; check help. Alternatively, open the database with `rtabmap-databaseViewer rtabmap.db` and inspect/export graph, occupancy and 3D map. Save screenshots of the reconstructed map and pose graph. Keep the full DB for loop-closure inspection. If available, `rtabmap-info rtabmap.db > database_info.txt` captures run information.

Record the run metadata: exact episode, source revision, frame/timestamp range, bag name, input topics, external odometry source, camera calibration, TF, launch parameters, map frame, filtering/decimation and software versions. Save `ros2 bag info` for the actual bag to `bag_info.txt`.

## 8. Evaluation (original proposal)

The proposal specifies absolute trajectory RMSE, relative pose error (evo), loop-closure precision and recall, and qualitative plus point-to-plane map comparison. Additional Chamfer distance and vertical RMSE can also be reported. Use the same episode and timestamps for every comparison.

### Trajectory

Convert the MARE per-frame rover pose metadata into `groundtruth_trajectory.txt` with eight TUM columns: timestamp (seconds), x y z (meters), qx qy qz qw. Verify the coordinate convention, orientation representation, timestamp domain and body frame using the metadata. Associate timestamps and align rigidly (SE(3), not scale correction for metric RGB-D). Record matched sample count and association tolerance. With evo installed:

```bash
evo_ape tum groundtruth_trajectory.txt estimated_trajectory.txt --align --pose_relation trans_part --plot
evo_rpe tum groundtruth_trajectory.txt estimated_trajectory.txt --align --pose_relation trans_part --delta 1 --delta_unit f --plot
```

These examples use consecutive exported poses, which are mapping keyframes and may not be all camera frames. Report that sampling difference; optionally evaluate a fixed travel distance too. Compare the input odometry baseline if available. Do not evaluate input truth against itself as a localization result.

### 3D mapping

Obtain the reference terrain for the same episode (DEM or a reference point cloud with known frame); crop to common observed coverage. For a dense reference built from the input depth and true camera transforms, disclose that this is a pose/map consistency evaluation, not independent depth accuracy. Align coordinate frames and report transformation and coverage. Compute point-to-plane distance with reliable reference normals; optionally report symmetric Chamfer distance (state whether squared) and elevation RMSE/bias. Include screenshots and discuss rocks/crater edges and gaps. Do not equate geometry reconstruction with obstacle detection precision unless a detection criterion and ground-truth labels are defined.

### Loop closure

Extract detected global loop closures from the database graph (not sequential odometry edges). Establish ground-truth revisits using matched true poses, a documented distance/orientation criterion and temporal separation. Compute precision and recall using consistent candidate pairs. If there are no eligible ground-truth revisits, report recall as not applicable rather than inventing scores. Keep the database and run statistics so the teammate can perform this step.

## 9. Troubleshooting

- No data for 5 seconds: ensure the bag is playing; verify topic names, message rates, header stamps, QoS, `/clock`, `use_sim_time` and camera/odometry TF.
- Check `ros2 topic list`, `ros2 topic hz /mare/rgb/image_raw`, `ros2 topic hz /mare/depth/image_raw`, `ros2 topic hz /odom` during playback. Use `ros2 run tf2_ros tf2_echo odom base_link` if these are the actual frame IDs.
- A GUI display failure is separate from the mapping process. Check DISPLAY/X11 configuration; the saved database can be inspected offline.
- A visible map or graph is not proof of accurate reconstruction. Sparse or layered geometry requires evaluation.

## 10. Handoff manifest (complete for the successful run)

| Field | Value |
|---|---|
| Dataset map | map_007 |
| Episode used for exported runs | map_007_ep02 (mrtab3) |
| Source revision / shard names | TODO |
| Frame/time range | TODO |
| Prepared bag archive/link | MARE-assisted-bags.tar (upload pending) |
| Database filename | `mare_ep02_20261201_100508.db` and `mare_ep02_20261201_103605.db` |
| Estimated pose file | Corresponding `_poses.txt` files in `mare_dataset/handoff/` |
| Ground truth metadata/pose file | TODO |
| PLY file | Corresponding `_cloud.ply` files in `mare_dataset/handoff/` |
| Occupancy grid | TODO |
| RTAB-Map version and configuration | TODO |
| Input odometry provenance | TODO |
| Evaluation status | Pending until computed from matched inputs |

### Existing exports (December 1, 2026)

Both Episode 2 runs already have database, cloud and pose exports in `mare_dataset/handoff/`. The earlier run and latest run are separate partial reconstructions; do not combine their point clouds or poses without an explicit alignment procedure. Three additional database files are retained as backups. Compare coverage and timestamp range before choosing a run for evaluation.

## References

- MARE dataset and citation: https://huggingface.co/datasets/raulcastar/mare-lunar-rover-dataset (CC BY 4.0)
- Castilla-Arquillo and Olivares-Mendez, *MARE: An Open-Source Lunar Rover Simulator with Shadow Ground Truth for Perception and Autonomy*, 2026, arXiv:2610.28465.
- RTAB-Map tools: https://introlab.github.io/rtabmap/api/latest/tools.html
- RTAB-Map pose export options: https://github.com/introlab/rtabmap/discussions/1489
- evo metrics: https://github.com/MichaelGrupp/evo/wiki/Metrics
- Original Group 9 proposal: *Evaluation of RTAB-Map's Performance On Lunar Surfaces*.
