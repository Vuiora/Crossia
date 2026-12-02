"""Paired, reproducible experiments for Crossia's first three fusion recipes."""

import copy
import inspect
import math
import platform
import random
import statistics


def _diffusion_trial(rng):
    """Move indivisible jobs on an eight-worker ring. Each probe budgets one move."""
    baseline = [rng.randrange(5, 13) for _ in range(8)]
    baseline[rng.randrange(8)] += rng.randrange(16, 33)
    candidate = baseline.copy()
    mean_load = statistics.mean(baseline)
    for _ in range(120):
        node = rng.randrange(8)
        neighbor = (node + rng.choice((-1, 1))) % 8
        if baseline[node]:
            baseline[node] -= 1
            baseline[neighbor] += 1
        high, low = node, neighbor
        if candidate[high] < candidate[low]:
            high, low = low, high
        if candidate[high] - candidate[low] >= 2:
            candidate[high] -= 1
            candidate[low] += 1
    return tuple(statistics.mean(abs(n - mean_load) for n in loads)
                 for loads in (baseline, candidate))


def _bayesian_trial(rng):
    """Estimate 40 independent latent values from three calibrated noisy sensors."""
    deviations = (0.5, 1.2, 2.0)
    precisions = [1.0 / sd ** 2 for sd in deviations]
    posterior_precision = 0.25 + sum(precisions)
    baseline_errors, candidate_errors = [], []
    for _ in range(40):
        truth = rng.gauss(0, 2)
        readings = [truth + rng.gauss(0, sd) for sd in deviations]
        baseline = statistics.mean(readings)
        candidate = sum(w * x for w, x in zip(precisions, readings)) / posterior_precision
        baseline_errors.append((baseline - truth) ** 2)
        candidate_errors.append((candidate - truth) ** 2)
    return statistics.mean(baseline_errors), statistics.mean(candidate_errors)


def _feedback_trial(rng):
    """Compare fixed admission with feedback under the same offered load and service."""
    target = 12
    baseline_queue = candidate_queue = target
    baseline_errors, candidate_errors = [], []
    for _ in range(90):
        offered = rng.randint(4, 10)
        service = rng.randint(2, 6)
        feedback_limit = min(8, max(0, 4 + round(0.5 * (target - candidate_queue))))
        baseline_queue = max(0, baseline_queue + min(offered, 4) - service)
        candidate_queue = max(0, candidate_queue + min(offered, feedback_limit) - service)
        baseline_errors.append(abs(baseline_queue - target))
        candidate_errors.append(abs(candidate_queue - target))
    return statistics.mean(baseline_errors), statistics.mean(candidate_errors)


_THEORIES = [
    {"id": "diffusion", "name": "热扩散", "discipline": "物理学",
     "description": "局部温度梯度驱动热量从高温区域流向低温区域。"},
    {"id": "bayesian-updating", "name": "贝叶斯更新", "discipline": "数学",
     "description": "用先验与观测似然更新未知状态的概率分布。"},
    {"id": "negative-feedback", "name": "负反馈控制", "discipline": "控制科学",
     "description": "根据当前状态与目标的偏差，反向调节系统输入。"},
]

_PROBLEMS = [
    {"id": "load-balancing", "name": "分布式负载均衡", "discipline": "计算机科学",
     "description": "在仅允许相邻节点交换任务的网络内消除队列热点。"},
    {"id": "sensor-fusion", "name": "多传感器状态估计", "discipline": "计算机科学",
     "description": "由精度各异的多个传感器读数估计同一潜在状态。"},
    {"id": "queue-control", "name": "队列准入控制", "discipline": "计算机科学",
     "description": "在服务能力波动时，调节任务准入以维持目标队长。"},
]

_RECIPES = {
    ("diffusion", "load-balancing"): {
        "trial": _diffusion_trial,
        "mapping": [{"source": "局部温度", "target": "节点队长"},
                    {"source": "温度梯度", "target": "相邻节点的队长差"},
                    {"source": "沿梯度传热", "target": "向短队列迁移一个任务"}],
        "hypothesis": "在存在热点的八节点环上，沿队长梯度迁移任务能比随机方向迁移更有效地降低最终负载偏差。",
        "critique": "热量可连续分割，任务是离散单元。队长差至少为二时才移动一个任务，避免相邻队列来回交换同一个单位的差异。",
        "metric": "节点负载平均绝对偏差", "unit": "个任务",
        "method": "每组在八节点环上随机设置一个热点。两种策略共享初始队列和 120 次随机邻边探测。基线沿抽样方向移动一个可用任务，候选策略沿队长梯度移动。记录最后各节点队长与全网均值的平均绝对偏差。",
        "limitations": "仿真假设同质节点、等成本任务和即时邻居状态，未计入读取队长及迁移开销。结果只与随机迁移基线比较。",
    },
    ("bayesian-updating", "sensor-fusion"): {
        "trial": _bayesian_trial,
        "mapping": [{"source": "先验分布", "target": "潜在状态的已知总体分布"},
                    {"source": "观测精度", "target": "传感器噪声方差的倒数"},
                    {"source": "后验均值", "target": "融合后的状态估计"}],
        "hypothesis": "当三个传感器具有独立、已知且不等的高斯噪声时，后验均值估计比传感器读数的算术平均具有更小的均方误差。",
        "critique": "精度权重依赖校准信息。算术平均基线不使用这些信息，因此需要在已知噪声模型的条件下解读结果。",
        "metric": "状态估计均方误差", "unit": "状态单位²",
        "method": "每组采样 40 个均值为 0、标准差为 2 的高斯状态。三个传感器叠加标准差分别为 0.5、1.2、2.0 的独立高斯噪声。对同一批读数分别计算算术平均及高斯后验均值，再与已知状态比较。",
        "limitations": "先验与噪声模型均与仿真过程匹配。相关噪声、系统偏置、校准漂移及非高斯状态需另行验证。此实验复现已有估计原理。",
    },
    ("negative-feedback", "queue-control"): {
        "trial": _feedback_trial,
        "mapping": [{"source": "设定值", "target": "目标队长 12"},
                    {"source": "误差信号", "target": "目标队长减去当前队长"},
                    {"source": "比例调节", "target": "按队长误差调整下一步准入限额"}],
        "hypothesis": "在给定的到达与服务分布下，按队长误差调节准入量，比使用恒定准入限额更接近目标队长。",
        "critique": "降低队长偏差可能改变实际吞吐或拒绝率。这里只检验队长控制这一项性能。",
        "metric": "队长平均绝对误差", "unit": "个任务",
        "method": "每组模拟 90 个时步，从目标队长 12 开始。两种策略共享每步 4 至 10 个任务的到达量和 2 至 6 个任务的服务容量。基线准入限额为 4，反馈策略使用增益 0.5，将限额限制在 0 至 8 之间。记录每步服务结束后的队长误差。",
        "limitations": "测试使用无观测延迟的单队列和固定目标。该指标无法说明吞吐、丢弃代价或端到端时延的改善。",
    },
}


def catalog():
    """Return independently mutable catalogue data and supported directed pairs."""
    return {"theories": copy.deepcopy(_THEORIES), "problems": copy.deepcopy(_PROBLEMS),
            "pairs": [{"theory_id": t, "problem_id": p} for t, p in _RECIPES]}


def _measure(trial, seed, trials):
    # Isolate replications and reuse each trial's exogenous draws for both arms.
    master = random.Random(seed)
    samples = []
    for _ in range(trials):
        baseline, candidate = trial(random.Random(master.getrandbits(128)))
        samples.append({"baseline": baseline, "candidate": candidate})
    baseline = statistics.mean(s["baseline"] for s in samples)
    candidate = statistics.mean(s["candidate"] for s in samples)
    wins = sum(s["candidate"] < s["baseline"] for s in samples)
    losses = sum(s["candidate"] > s["baseline"] for s in samples)
    n = wins + losses
    p_value = sum(math.comb(n, k) for k in range(wins, n + 1)) / 2 ** n
    return {"baseline": baseline, "candidate": candidate, "trials": trials,
            "samples": samples, "p_value": p_value, "wins": wins,
            "supported": candidate < baseline and p_value < 0.05}


def run_experiment(theory_id, problem_id, seed):
    """Run a registered pair, returning its evidence, assumptions and replay program."""
    if not isinstance(seed, int) or isinstance(seed, bool):
        raise ValueError("种子必须是整数。")
    if not isinstance(theory_id, str) or not isinstance(problem_id, str):
        raise ValueError("理论与问题 ID 必须是字符串。")
    recipe = _RECIPES.get((theory_id, problem_id))
    if recipe is None:
        raise ValueError("当前没有为该理论与目标问题注册配对实验。")
    trial = recipe["trial"]
    result = copy.deepcopy({k: v for k, v in recipe.items() if k != "trial"})
    trials = 48
    result.update(_measure(trial, seed, trials))
    result.update({"seed": seed, "direction": "lower", "theory_id": theory_id,
                   "problem_id": problem_id, "evidence_type": "paired_simulation",
                   "runtime": f"{platform.python_implementation()} {platform.python_version()}",
                   "decision_rule": "候选均值低于基线，且配对单侧符号检验 p < 0.05。忽略平局，只评估本次仿真条件。"})
    result["code"] = "\n\n".join((
        "import json\nimport math\nimport random\nimport statistics",
        inspect.getsource(trial).rstrip(), inspect.getsource(_measure).rstrip(),
        f"print(json.dumps(_measure({trial.__name__}, {seed}, {trials}), indent=2))\n",
    ))
    return result
