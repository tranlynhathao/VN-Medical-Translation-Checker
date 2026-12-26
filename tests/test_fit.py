"""The package that trains all the runs in one session."""

import json
from pathlib import Path

import fit
import make_kaggle


def test_the_nine_runs_are_three_arms_by_three_seeds():
    assert len(make_kaggle.ALL_RUNS) == 9 == len(set(make_kaggle.ALL_RUNS))
    data, out = Path("d"), Path("o")
    got = {run: fit.arguments(run, data, out, {"epochs": 4, "steps": None}) for run in make_kaggle.ALL_RUNS}
    assert all(("--half" in args) == run.startswith("real-half") for run, args in got.items())
    assert all(args[args.index("--arm") + 1] == run.split("-")[0] for run, args in got.items())
    assert len({args[1] for args in got.values()}) == 9 and "--steps" not in got["real-full:0"]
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
