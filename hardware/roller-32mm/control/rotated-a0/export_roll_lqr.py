"""Package the A0 roll-balance experiment for Sim2Real."""
from pathlib import Path
import json
import math
import sys
from xml.etree import ElementTree as ET
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from export_lqr import (
    DIM, LIMIT, MODEL_PATH, POLICY_PATH, PROFILE_PATH, TEMPLATE, controller_onnx,
    integrity, json_bytes, runtime_profile,
)

ID = "selfrising-roller-32mm-a0-lqr"
TITLE = "32 mm 滚轮转 90° · A0 下舵机平衡实验"
POLICY_LABEL = "32 mm roller A0 Roll LQR"
DATE = "2026-12-03T00:00:00Z"


def profile_from(template, root_z, trim):
    p = runtime_profile(template, root_z)
    p.update(id=ID, name=TITLE)
    p["assembly"].update(projectId=ID)
    p["policy"]["label"] = POLICY_LABEL
    for group, name, text in zip(p["observation"]["groups"], ("roll", "roll_rate"),
                                 ("Body roll (rad)", "Body X gyro (rad/s)")):
        group.update(id=name, label=text, source=text)
    p["observation"]["assignments"].update({
        "obs:0:1": "derived:base_euler:Roll", "obs:1:2": "state:root_ang_vel:Wx",
    })
    action = p["action"]
    lower = action["groups"][0]
    lower["source"] = "Target angle offset from the pretrimmed lower joint"
    lower["control"].update(initialAngle=trim, limit=LIMIT + abs(trim))
    action["control"][lower["id"]] = lower["control"]
    for group, label in zip(action["groups"][2:], (
        "Pending target relative to trim", "Predicted roll", "Predicted lower joint relative to trim",
        "Predicted roll rate", "Predicted lower joint rate",
    )):
        group["label"] = label
    runtime = p["runtime"]
    runtime["projectId"] = ID
    runtime["pose"]["jointPositions"] = {"servo1_joint": trim, "servo2_joint": 0}
    runtime["perturbation"]["strengthN"] = .010
    runtime["notes"] = [
        "Experimental: 32 mm roller rotated -90 degrees about Z; the lower joint controls body roll.",
        "Starts from an already trimmed position; this is a simulation experiment awaiting hardware validation.",
    ]
    p["sim2real"]["extensions"]["stackforce.board-profile.v1"]["benchOnly"] = True
    return p


def build():
    params = json.loads((HERE / "controller.json").read_text())
    trim = params["state_reference"][1]
    model = controller_onnx(params, model_id=ID, active_servo=0)
    with ZipFile(HERE / "roller32-a0-mujoco.zip") as source:
        root = ET.fromstring(source.read("robot.xml"))
        assert len(root.findall("actuator/*")) == 2
        key = root.find("./keyframe/key[@name='upright']")
        qpos = [float(v) for v in key.get("qpos").split()]
        assert math.isclose(qpos[7], trim) and qpos[8] == 0
        for i in range(DIM - 2):
            ET.SubElement(root.find("actuator"), "motor", name=f"state_{i:03}", joint="servo1_joint", gear="0")
        key.set("ctrl", key.get("ctrl") + " 0" * (DIM - 2))
        ET.indent(root)
        entries = {"module/asset/" + n: source.read(n) for n in source.namelist() if n.endswith(".stl")}
    entries[MODEL_PATH] = ET.tostring(root, encoding="utf-8")
    with ZipFile(TEMPLATE) as source:
        p = profile_from(json.loads(source.read(PROFILE_PATH)), qpos[2], trim)
    entries[PROFILE_PATH] = entries["sim2sim/sim2sim.profile.json"] = json_bytes(p)
    entries[POLICY_PATH] = model
    manifest = {
        "schema_version": "1.0", "bundle_type": "stackforce_sim2sim_project_bundle", "compatibility_level": "sim2sim_ready",
        "bundle_id": ID, "name": TITLE, "producer": {"name": "StackForce", "recipe_schema": "2.0"},
        "created_at": DATE, "created_at_utc": DATE, "source": {"kind": "local"},
        "project": {"id": ID, "name": TITLE, "profile_id": ID, "browser_job_id": None},
        "module": {"root": "module", "asset_root": MODEL_PATH, "policy": POLICY_PATH, "sim2sim_profile": PROFILE_PATH},
        "policy": {"format": "onnx", "path": POLICY_PATH, "obs_dim": DIM, "action_dim": DIM},
        "asset": {"format": "mjcf", "root": MODEL_PATH, "files": sorted(n for n in entries if n.startswith("module/asset/"))},
        "integrity": integrity(entries),
    }
    entries["manifest.json"] = json_bytes(manifest)
    (HERE / "roller32-a0-lqr.onnx").write_bytes(model)
    with ZipFile(HERE / "roller32-a0-lqr.sim", "w") as bundle:
        for name, data in sorted(entries.items()):
            bundle.writestr(ZipInfo(name, date_time=(2026, 12, 3, 0, 0, 0)), data, compress_type=ZIP_DEFLATED)


if __name__ == "__main__":
    build()
