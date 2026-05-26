from __future__ import annotations

import json
from pathlib import Path

import pytest

from visualizer.open_evolution_tree import ROOT, load_manifest, resolve_repo_relative


def test_load_manifest_accepts_version_one(tmp_path: Path):
    manifest = {
        "version": 1,
        "title": "Tetris Policy Evolution",
        "seed": 20,
        "root": {"id": "random_seed", "label": "Random", "replay": "artifacts/replays/evolution/random.json"},
        "branches": [{"id": "nn", "label": "NN", "nodes": []}],
    }
    path = tmp_path / "evolution_tree.json"
    path.write_text(json.dumps(manifest), encoding="utf-8")

    assert load_manifest(path)["title"] == "Tetris Policy Evolution"


def test_load_manifest_rejects_missing_branches(tmp_path: Path):
    path = tmp_path / "bad.json"
    path.write_text(json.dumps({"version": 1, "root": {}}), encoding="utf-8")

    with pytest.raises(ValueError, match="branches"):
        load_manifest(path)


def test_resolve_repo_relative_stays_inside_repo():
    resolved = resolve_repo_relative("visualizer/evolution_tree.html")

    assert resolved == (ROOT / "visualizer" / "evolution_tree.html").resolve()


def test_resolve_repo_relative_rejects_parent_escape():
    with pytest.raises(ValueError, match="escapes"):
        resolve_repo_relative("../outside.json")
