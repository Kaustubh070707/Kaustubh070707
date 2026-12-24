"""Episode QA gate for multimodal robot demonstrations.

Ingests episodes with camera, joint/action and tactile streams, checks stream
alignment and signal quality, scores each episode and assigns
PASS / REVIEW / EXCLUDE with quarantine reasons. Bad episodes are quarantined
with reasons, never silently dropped.
"""
import math
import random


def make_episode(episode_id, corrupt=None, frames=60, seed=7):
    rng = random.Random(seed + episode_id)
    camera_ts = [round(i / 30, 3) for i in range(frames)]
    joints = [[round(math.sin(i / 8 + j) + rng.uniform(-0.01, 0.01), 4) for j in range(6)] for i in range(frames)]
    tactile = [round(0.5 + 0.2 * math.sin(i / 5) + rng.uniform(-0.01, 0.01), 4) for i in range(frames)]
    if corrupt == "timestamp_jump":
        camera_ts[30:] = [t + 2.0 for t in camera_ts[30:]]
    elif corrupt == "nan_joints":
        joints[10][2] = float("nan")
    elif corrupt == "frozen_tactile":
        tactile = [0.5] * frames
    elif corrupt == "action_spike":
        joints[25] = [9.9] * 6
    elif corrupt == "dropped_frames":
        camera_ts = camera_ts[:20] + camera_ts[40:]
        joints = joints[:20] + joints[40:]
        tactile = tactile[:20] + tactile[40:]
    return {"id": episode_id, "camera_ts": camera_ts, "joints": joints, "tactile": tactile}


def check_episode(ep):
    """Return (score 0-100, verdict, reasons)."""
    reasons = []
    penalty = 0
    ts, joints, tactile = ep["camera_ts"], ep["joints"], ep["tactile"]

    if not (len(ts) == len(joints) == len(tactile)):
        reasons.append("stream length mismatch")
        penalty += 40
    gaps = [round(b - a, 3) for a, b in zip(ts, ts[1:])]
    if any(g <= 0 for g in gaps):
        reasons.append("non-monotonic camera timestamps")
        penalty += 40
    if gaps and max(gaps) > 0.2:
        reasons.append(f"camera timestamp gap {max(gaps)}s (drift/dropped frames)")
        penalty += 30
    if any(math.isnan(v) for row in joints for v in row):
        reasons.append("NaN in joint/action stream")
        penalty += 40
    if tactile and max(tactile) - min(tactile) < 1e-6:
        reasons.append("frozen tactile channel")
        penalty += 25
    jerk = max((abs(b - a) for r1, r2 in zip(joints, joints[1:]) for a, b in zip(r1, r2)), default=0)
    if jerk > 1.0:
        reasons.append(f"action spike/jerk {jerk:.2f}")
        penalty += 25

    score = max(0, 100 - penalty)
    verdict = "PASS" if score >= 90 else "REVIEW" if score >= 60 else "EXCLUDE"
    return score, verdict, reasons


def run_qa(episodes):
    results = []
    for ep in episodes:
        score, verdict, reasons = check_episode(ep)
        results.append({"episode_id": ep["id"], "score": score, "verdict": verdict, "reasons": reasons})
    manifest = {
        "dataset_version": "episode-qa-v1",
        "episodes": len(results),
        "pass": sum(r["verdict"] == "PASS" for r in results),
        "review": sum(r["verdict"] == "REVIEW" for r in results),
        "exclude": sum(r["verdict"] == "EXCLUDE" for r in results),
        "results": results,
    }
    return manifest


def demo_episodes():
    kinds = [None, None, None, "timestamp_jump", "nan_joints", "frozen_tactile", "action_spike", "dropped_frames"]
    return [make_episode(i, corrupt=k) for i, k in enumerate(kinds)]
