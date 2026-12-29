"""Offline regressions for DE-Arch judge completion handling."""
from types import SimpleNamespace
from unittest.mock import patch

import pytest

import evaluate


@pytest.mark.parametrize("content", ['{"总得分":', '{"总得分": 7}'])
def test_truncated_judgment_is_an_error(tmp_path, monkeypatch, content):
    task, summary, calls = run_judge(tmp_path, monkeypatch, "length", content)
    assert calls == 1
    assert "finish_reason=length" in task["error"]
    assert task["actual_score"] == 0
    assert not summary["tasks"][0]["success"]


@pytest.mark.parametrize("score", [0, 7])
def test_completed_judgment_is_scored(tmp_path, monkeypatch, score):
    task, summary, calls = run_judge(tmp_path, monkeypatch, "stop", '{"总得分": %d}' % score)
    assert calls == 1
    assert task["actual_score"] == score
    assert summary["tasks"][0]["success"]


def run_judge(tmp_path, monkeypatch, reason, content):
    monkeypatch.chdir(tmp_path)
    gold = tmp_path / "gold.jsonl"
    gold.write_text('{"id":"task-zh","question":"Q","rubric":"总分 10 分"}\n', encoding="utf-8")
    (tmp_path / "task-zh.yaml").write_text("tables: []", encoding="utf-8")
    monkeypatch.setitem(evaluate.SUPPORTED_MODELS, "judge", {
        "base_url": "", "api_version": "", "api_key": "", "max_tokens": 100,
    })
    evaluator = evaluate.DEDEvaluator(
        eval_model="judge", gold_zh_jsonl=str(gold), gold_en_jsonl=str(tmp_path / "unused"),
    )
    choice = SimpleNamespace(finish_reason=reason, message=SimpleNamespace(content=content))
    with patch.object(evaluate.openai, "AzureOpenAI") as client:
        create = client.return_value.chat.completions.create
        create.return_value = SimpleNamespace(choices=[choice])
        task = evaluator.evaluate_single_task(str(tmp_path), "task-zh")
    return task, evaluator.create_summary([task]), create.call_count
