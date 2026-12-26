"""The package that trains all the runs in one session."""

import hashlib
import json
import subprocess
import threading
from pathlib import Path

import fit
import make_kaggle
import pytest


def test_the_six_runs_are_two_sizes_by_three_seeds():
    assert len(make_kaggle.ALL_RUNS) == 6 == len(set(make_kaggle.ALL_RUNS))
    data, out = Path("d"), Path("o")
    got = {run: fit.arguments(run, data, out, {"epochs": 4, "steps": None}) for run in make_kaggle.ALL_RUNS}
    assert all(("--half" in args) == run.startswith("real-half") for run, args in got.items())
    assert all(args[args.index("--arm") + 1] == "real" and "--picked" in args for args in got.values())
    assert [run for run, args in got.items() if "--export" in args] == ["real-full:0"]
    assert len({args[1] for args in got.values()}) == 6 and "--steps" not in got["real-full:0"]
    assert fit.arguments("real-full:0", data, out, {"epochs": 1, "steps": 200})[-2:] == ["--steps", "200"]


def test_the_script_holds_every_file_the_trainer_opens(tmp_path, monkeypatch):
    make_kaggle.write(tmp_path, "someone/x1", "fit", {"runs": []}, True)
    meta = json.loads((tmp_path / "kernel-metadata.json").read_text())
    assert meta["is_private"] and meta["enable_gpu"] and meta["title"] == "x1"
    # Unpack it as the machine would, then stop before the job itself starts.
    source = (tmp_path / "main.py").read_text().replace('main(job["payload"], Path("out.jsonl"))', "")
    monkeypatch.chdir(tmp_path)
    monkeypatch.syspath_prepend(str(tmp_path))
    exec(compile(source, "main.py", "exec"), {"__name__": "unpacked"})
    for name in (*make_kaggle.TRAINER, "fit.py"):
        assert (tmp_path / "pkg" / name).is_file(), name


def test_two_runs_share_a_card_when_asked(tmp_path, monkeypatch):
    beside = threading.Barrier(2, timeout=10)
    cards = []

    def ran(args, **kw):
        if str(args[1]).endswith("train_tagger.py"):
            cards.append(kw["env"].get("CUDA_VISIBLE_DEVICES"))
            assert kw["env"]["USE_HUB_KERNELS"] == "NO"
            beside.wait()  # passes only if both runs are going at once
        return subprocess.CompletedProcess(args, 0, stdout="")

    monkeypatch.setattr(fit, "cards", lambda: ["0"])
    monkeypatch.setattr(fit, "watch", lambda peak, stop: None)
    monkeypatch.setattr(fit.subprocess, "run", ran)
    payload = {"train": [], "check": [], "labels": [], "picked": {}, "left_out": {}, "version": {}, "runs": ["real-full:0", "real-full:1"], "per_card": 2,
               "steps": None, "epochs": 1, "install": False, "pins": {"tagger": {"repo": "a/b", "revision": "c"}}}  # fmt: skip
    for name in ("real-full-0", "real-full-1"):
        (tmp_path / "runs" / name).mkdir(parents=True)
    fit.main(payload, tmp_path / "out.jsonl")
    assert cards == ["0", "0"]
    sums = dict(line.split("  ")[::-1] for line in (tmp_path / "runs/SHA256SUMS").read_text().splitlines())
    assert {"data/train.jsonl", "data/labels.jsonl", "times.json"} <= set(sums)
    assert sums["times.json"] == hashlib.sha256((tmp_path / "runs/times.json").read_bytes()).hexdigest()


def test_nothing_is_packed_that_the_data_checks_did_not_pass(tmp_path):
    for name in ("train", "check", "labels"):
        (tmp_path / f"{name}.jsonl").write_text("{}\n")
    (tmp_path / "left_out.json").write_text("{}")
    picked = tmp_path / "picked.json"
    picked.write_text("{}")
    files = ["train.jsonl", "check.jsonl", "labels.jsonl", "left_out.json", "picked.json"]
    sums = {name: hashlib.sha256((tmp_path / name).read_bytes()).hexdigest() for name in files}
    (tmp_path / "ready.json").write_text(json.dumps({"problems": ["too few"], "sha256": sums}))
    with pytest.raises(SystemExit, match="too few"):
        make_kaggle.fit_payload(tmp_path, picked)
    (tmp_path / "ready.json").write_text(json.dumps({"problems": [], "sha256": sums}))
    assert make_kaggle.fit_payload(tmp_path, picked)["version"]["sha256"] == sums
    (tmp_path / "check.jsonl").write_text('{"changed": 1}\n')
    with pytest.raises(SystemExit, match="not the ones"):
        make_kaggle.fit_payload(tmp_path, picked)
