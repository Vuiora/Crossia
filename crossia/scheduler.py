"""Choose a supported experiment and record the plan before the simulation runs."""

import json
import os
import random
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


class SchedulingError(Exception):
    """The optional model failed to return an executable plan."""


def scheduler_config():
    key = os.environ.get("OPENAI_API_KEY", "").strip()
    model = os.environ.get("OPENAI_MODEL", "").strip() or "gpt-4.1-mini"
    return key, model


def _model_plan(key, model, options, knowledge):
    theory_names = {item["id"]: item["name"] for item in knowledge["theories"]}
    problem_names = {item["id"]: item["name"] for item in knowledge["problems"]}
    choices = {
        str(index): {
            "theory": theory_names[pair["theory_id"]],
            "problem": problem_names[pair["problem_id"]],
        }
        for index, pair in enumerate(options)
    }
    body = {
        "model": model,
        "store": False,
        "instructions": (
            "你是 Crossia 的实验调度员。根据候选目录选择一个实验。"
            "用中文写一句实验前的选择理由，并指出一个值得检验的迁移假设。"
            "实验尚未执行，不要报告结论、数据或文献。"
        ),
        "input": json.dumps(choices, ensure_ascii=False),
        "text": {"format": {
            "type": "json_schema", "name": "fusion_schedule", "strict": True,
            "schema": {
                "type": "object",
                "properties": {
                    "selection": {"type": "string", "enum": list(choices)},
                    "rationale": {"type": "string"},
                },
                "required": ["selection", "rationale"],
                "additionalProperties": False,
            },
        }},
    }
    request = Request(
        "https://api.openai.com/v1/responses",
        data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {key}"},
        method="POST",
    )
    try:
        with urlopen(request, timeout=45) as response:
            data = json.load(response)
        if data.get("status") != "completed":
            raise ValueError("incomplete")
        message = "".join(
            part["text"] for item in data["output"] if item["type"] == "message"
            for part in item["content"] if part["type"] == "output_text"
        )
        plan = json.loads(message)
        selection = plan["selection"]
        note = plan["rationale"].strip()
        if selection not in choices or not note or len(note) > 2000:
            raise ValueError("invalid schedule")
        return options[int(selection)], note
    except HTTPError as exc:
        raise SchedulingError(f"GPT 调度请求失败（HTTP {exc.code}），请检查服务端配置或稍后重试。") from exc
    except (URLError, TimeoutError, OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
        raise SchedulingError("GPT 调度未返回有效计划，请稍后重试或检查服务端配置。") from exc


def schedule(knowledge, mode, theory_id, problem_id, seed):
    options = [
        pair for pair in knowledge["pairs"]
        if (theory_id is None or pair["theory_id"] == theory_id)
        and (problem_id is None or pair["problem_id"] == problem_id)
    ]
    if not options:
        raise ValueError("该理论与问题的组合尚无可执行实验。")

    key, model = scheduler_config()
    if mode == "random":
        # Sample without replacement. The saved pair and seed identify the simulation.
        rng = random.Random(seed)
        options = rng.sample(options, min(2 if key else 1, len(options)))
    if key:
        pair, note = _model_plan(key, model, options, knowledge)
        return pair, "gpt", model, note
    note = "按种子从实验目录随机抽取组合。" if mode == "random" else "按指定条件匹配实验目录中的组合。"
    return options[0], "local", None, note
