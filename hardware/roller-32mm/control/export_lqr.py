"""Build the roller balance ONNX and a Sim2Real project from the published CAD model."""
from __future__ import annotations

import copy
import hashlib
import json
import math
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

import numpy as np
import onnx
from onnx import TensorProto, helper, numpy_helper

HERE = Path(__file__).resolve().parent
TEMPLATE = HERE.parents[2] / "SelfRising-ESP32.sim"
MODEL = HERE.parent / "SelfRising-32mm-roller-MuJoCo.zip"
MODEL_PATH = "module/asset/model.xml"
POLICY_PATH = "module/policy/policy.onnx"
PROFILE_PATH = "module/config/sim2sim.profile.json"
ID = "selfrising-roller-32mm-lqr"
TITLE = "32 mm 滚轮不倒翁 · LQR 前后平衡"
DIM = 7
LIMIT = math.radians(55)
STEP_LIMIT = math.radians(24)
JOINT_LIMIT = math.pi / 2
DT = .020


def json_bytes(obj):
    return (json.dumps(obj, ensure_ascii=False, indent=2) + "\n").encode()


def controller_onnx(parameters, *, model_id=ID, active_servo=1):
    a = np.array(parameters["a"])
    b = np.array(parameters["b"])
    update = np.array(parameters["observer_gain"])
    gains = np.array(parameters["lqr_gain"])
    ref = np.array(parameters["state_reference"])
    trim = parameters["command_reference_rad"]
    c = np.eye(4)[[0, 2]]
    mask = np.diag([0, 1, 0, 1])
    initializers, nodes = [], []

    def constant(name, value, dtype=np.float32):
        initializers.append(numpy_helper.from_array(np.array(value, dtype=dtype), name))
        return name

    def op(operator, output, *inputs, **attrs):
        nodes.append(helper.make_node(operator, inputs, [output], **attrs))
        return output

    def cut(name, start, end):
        return op("Slice", name, "obs", constant(name+"_start", [start], np.int64),
                  constant(name+"_end", [end], np.int64), constant(name+"_axis", [1], np.int64))

    roll = active_servo == 0
    measurement = cut("imu_roll_and_rate" if roll else "imu_pitch_and_rate", 0, 2)
    pending = cut("pending_target", 2, 3)
    predicted = cut("predicted_state", 3, 7)
    relative = predicted if roll else op("Sub", "prediction_about_trim", predicted, constant("state_trim", ref))
    observer_prior = op("MatMul", "observer_prior", relative, constant("prior_weights", (mask @ (np.eye(4)-update @ c)).T))
    observer_measured = op("MatMul", "observer_measured", measurement, constant("imu_weights", (mask @ update + c.T).T))
    state = op("Add", "corrected_state_about_trim", observer_prior, observer_measured)
    command_trim = constant("command_trim", [trim])
    command_relative = pending if roll else op("Sub", "command_about_trim", pending, command_trim)
    target_base = op("Add", "pending_absolute", pending, command_trim) if roll else pending
    state_delta = op("MatMul", "state_delta", state, constant("state_gain", -gains[:4].reshape(4, 1)))
    command_delta = op("Mul", "command_delta", command_relative, constant("command_gain", [-gains[4]]))
    delta = op("Add", "delta", state_delta, command_delta)
    bounded_delta = op("Min", "bounded_delta", op("Max", "delta_floor", delta,
                       constant("minus_step_limit", [-STEP_LIMIT])), constant("step_limit", [STEP_LIMIT]))
    goal = op("Add", "goal", target_base, bounded_delta)
    next_target = op("Min", "next_target", op("Max", "target_floor", goal,
                      constant("minus_limit", [-LIMIT])), constant("limit", [LIMIT]))
    prediction = op("Add", "next_prediction_about_trim",
                    op("MatMul", "state_prediction", state, constant("a", a.T)),
                    op("MatMul", "command_prediction", command_relative, constant("b", b.reshape(1,4))))
    if roll:
        # Both the feedback memory and the motor action use offsets so that
        # a zero-initialized runtime starts from the calibrated roll trim.
        next_relative = op("Sub", "next_relative_target", next_target, command_trim)
        lower = op("Add", "lower_offset", pending, constant("lower_static_offset", [trim - ref[1]]))
        op("Concat", "actions", lower, constant("upper_servo_neutral", [[0.]]), next_relative, prediction, axis=1)
    else:
        next_prediction = op("Add", "next_prediction", prediction, "state_trim")
        op("Concat", "actions", constant("lower_servo_neutral", [[0.]]), pending, next_target, next_prediction, axis=1)
    graph = helper.make_graph(nodes, model_id, [helper.make_tensor_value_info("obs", TensorProto.FLOAT, [1, DIM])],
                              [helper.make_tensor_value_info("actions", TensorProto.FLOAT, [1, DIM])], initializers)
    model = helper.make_model(graph, producer_name="StackForce", ir_version=8, opset_imports=[helper.make_opsetid("", 13)])
    helper.set_model_props(model, {
        "controller": "Delay-augmented LQR with IMU-corrected linear observer",
        "control_hz": "50",
        "measurement": "body roll (rad), body X angular velocity (rad/s)" if roll else
                       "body pitch (rad), body Y angular velocity (rad/s)",
        "memory": "pending lower target and predicted roll/joint states relative to trim; initialize at zero" if roll else
                  "pending upper target, predicted pitch, joint position, pitch rate, joint velocity; initialize at zero",
        "output": "delayed lower offset from calibrated start angle, upper neutral, relative memory" if roll else
                  "lower target, delayed upper target, next pending target, next predicted state",
    })
    onnx.checker.check_model(model, full_check=True)
    return model.SerializeToString()


def runtime_profile(template, root_z):
    p = copy.deepcopy(template)
    p.update(id=ID, name=TITLE, exampleId=None, source="local", browserJobId=None)
    p["model"] = {"format": "mjcf", "rootPath": "model.xml"}
    p["assembly"].update(projectId=ID, source="local", assetBaseUri="", notes=[])
    p["policy"] = {
        "label": "32 mm wheel LQR + IMU observer", "format": "onnx", "bundlePath": POLICY_PATH,
        "inputName": "obs", "outputName": "actions", "observationDim": DIM, "actionDim": DIM,
        "inputShapes": [{"name": "obs", "shape": [1, DIM]}], "outputShapes": [{"name": "actions", "shape": [1, DIM]}],
    }
    obs = [
        ("pitch", "Body pitch (rad)", "[0:1]", 1, "base_orientation"),
        ("pitch_rate", "Body Y gyro (rad/s)", "[1:2]", 1, "base_angular_velocity"),
        ("controller_memory", "LQR observer memory", "[2:7]", 5, "previous_action"),
    ]
    assignments = ["derived:base_euler:Pitch", "state:root_ang_vel:Wy",
                   *(f"history:previous_action:action{i}" for i in range(2, DIM))]
    p["observation"] = {
        "inputName": "obs", "dim": DIM,
        "groups": [{"id": name, "label": label, "span": span, "dim": dim, "source": label,
                    "sourceType": kind, "targetMode": "manual", "requirements": []}
                   for name, label, span, dim, kind in obs],
        "assignments": {f"obs:{i}:{i+1}": source for i, source in enumerate(assignments)},
        "transforms": {}, "removedAssignments": {},
    }
    a = p["action"]
    a["dim"] = DIM
    a["groups"] = a["groups"][:DIM]
    labels = ["Pending target", "Predicted pitch", "Predicted upper joint", "Predicted pitch rate", "Predicted joint rate"]
    for idx, group in enumerate(a["groups"]):
        if idx < 2:
            group["control"] = {"mode": "position", "kp": .5, "kd": .04, "scale": 1, "offset": 0,
                                "sign": 1, "initialAngle": 0, "limit": LIMIT}
            group["source"] = "Absolute target angle in radians"
        else:
            group["label"] = labels[idx-2]
    a["jointAssignments"] = {group["id"]: group["target"] for group in a["groups"]}
    a["control"] = {group["id"]: group["control"] for group in a["groups"]}
    r = p["runtime"]
    r.update(projectId=ID, notes=["1000 Hz simulation / 50 Hz LQR", "Only the first two outputs drive PWM servos."],
             perturbation={"strengthN": .030})
    r["pose"].update(resetKeyframe="upright", defaultKeyframe="upright", rootOffset=[0, 0, root_z],
                     groundPreset="model_only", rootZMode="absolute")
    previous = next(item for item in r["adapters"]["adapters"] if item["type"] == "previous_action")
    previous["params"]["actionDim"] = DIM
    previous["outputs"][0]["length"] = DIM
    physical = p["sim2real"]
    physical["extensions"] = {key: value for key, value in physical["extensions"].items() if key in (
        "stackforce.observation-routing.v1", "stackforce.board-profile.v1",
    )}
    for binding in physical["actuator"]["bindings"]:
        binding["runEnabled"] = False
        binding["actuatorCalibration"].update(aligned=False, softMinRad=-LIMIT, softMaxRad=LIMIT)
    return p


def digest(data):
    return hashlib.sha256(data).hexdigest()


def integrity(entries):
    files = [{"path": path, "size": len(payload), "sha256": digest(payload)}
             for path, payload in sorted(entries.items())]
    layer = sorted(digest((item["path"] + "\0" + item["sha256"]).encode()) for item in files)
    while len(layer) > 1:
        layer = [digest(bytes.fromhex(layer[i] + layer[min(i+1, len(layer)-1)])) for i in range(0, len(layer), 2)]
    return {"algorithm": "SHA-256", "merkle": "binary-pair-v1", "merkleRoot": layer[0], "files": files}


def build():
    parameters = json.loads((HERE / "controller.json").read_text())
    model = controller_onnx(parameters)
    with ZipFile(MODEL) as source:
        xml = ET.fromstring(source.read("robot.xml"))
        entries = {"module/asset/" + name: source.read(name) for name in source.namelist() if name.endswith(".stl")}
    servo = xml.find("actuator")
    keyframe = xml.find("./keyframe/key[@name='upright']")
    root_z = float(keyframe.get("qpos").split()[2])
    for i in range(DIM - 2):
        ET.SubElement(servo, "motor", name=f"state_{i:03}", joint="servo1_joint", gear="0")
    ET.indent(xml)
    entries[MODEL_PATH] = ET.tostring(xml, encoding="utf-8")
    with ZipFile(TEMPLATE) as source:
        template_profile = json.loads(source.read(PROFILE_PATH))
    profile = runtime_profile(template_profile, root_z)
    entries[PROFILE_PATH] = entries["sim2sim/sim2sim.profile.json"] = json_bytes(profile)
    entries[POLICY_PATH] = model
    manifest = {
        "schema_version": "1.0", "bundle_type": "stackforce_sim2sim_project_bundle", "compatibility_level": "sim2sim_ready",
        "bundle_id": ID, "name": TITLE, "producer": {"name": "StackForce", "recipe_schema": "2.0"},
        "created_at_utc": "2026-12-02T00:00:00Z", "created_at": "2026-12-02T00:00:00Z",
        "project": {"id": ID, "name": TITLE, "profile_id": ID, "browser_job_id": None},
        "source": {"kind": "local"},
        "module": {"root": "module", "asset_root": MODEL_PATH, "policy": POLICY_PATH, "sim2sim_profile": PROFILE_PATH},
        "policy": {"format": "onnx", "path": POLICY_PATH, "obs_dim": DIM, "action_dim": DIM},
        "asset": {"format": "mjcf", "root": MODEL_PATH, "files": sorted(p for p in entries if p.startswith("module/asset/"))},
        "integrity": integrity(entries),
    }
    entries["manifest.json"] = json_bytes(manifest)
    (HERE / "roller32-lqr.onnx").write_bytes(model)
    with ZipFile(HERE / "roller32-lqr.sim", "w") as bundle:
        for path, data in sorted(entries.items()):
            bundle.writestr(ZipInfo(path, date_time=(2026, 12, 2, 0, 0, 0)), data, compress_type=ZIP_DEFLATED)


if __name__ == "__main__":
    build()
