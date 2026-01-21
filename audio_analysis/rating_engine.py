from dataclasses import dataclass
from typing import Any, Dict, Optional, Tuple, List

import yaml

Color = str  # "green" | "yellow" | "red"


@dataclass
class MetricRating:
    key: str
    value: Any
    color: Color
    label: str
    reason: str
    message: Optional[str] = None


@dataclass
class RatingResult:
    per_metric: Dict[str, MetricRating]
    overall_color: Color
    overall_reason: str
    acceptable: bool  # based on overall.acceptable_colors
    legacy_overall_score: Optional[float] = None  # keep optional


def rollup_families(
    thresholds: Dict[str, Any],
    per_metric: Dict[str, MetricRating],
) -> Tuple[Dict[str, Dict[str, Any]], Optional[Color], Optional[str]]:
    families_cfg = thresholds.get("families", {}) if isinstance(thresholds, dict) else {}
    groups = families_cfg.get("groups", {}) if isinstance(families_cfg, dict) else {}
    if not isinstance(groups, dict) or not groups:
        return {}, None, None

    rollup_cfg = families_cfg.get("rollup", {}) if isinstance(families_cfg, dict) else {}
    method = rollup_cfg.get("method", "counts")
    red_if_any = rollup_cfg.get("red_if_any", True)
    red_min = rollup_cfg.get("red_min")
    yellow_min = rollup_cfg.get("yellow_min", 1)
    yellow_if_any = rollup_cfg.get("yellow_if_any", False)
    green_min_score = rollup_cfg.get("green_min", 0.85)
    yellow_min_score = rollup_cfg.get("yellow_min", 0.65)

    family_ratings: Dict[str, Dict[str, Any]] = {}
    red_families = []
    yellow_families = []

    for family_key, cfg in groups.items():
        if not isinstance(cfg, dict):
            continue
        label = cfg.get("label", family_key)
        metrics = cfg.get("metrics", []) if isinstance(cfg.get("metrics", []), list) else []
        colors = [per_metric[m].color for m in metrics if m in per_metric]
        if not colors:
            continue
        red_count = sum(1 for c in colors if c == "red")
        yellow_count = sum(1 for c in colors if c == "yellow")
        green_count = sum(1 for c in colors if c == "green")

        family_color = "green"
        family_score = None
        if method == "weighted":
            weights = cfg.get("weights", {}) if isinstance(cfg.get("weights", {}), dict) else {}
            weighted_sum = 0.0
            total_weight = 0.0
            for metric_key in metrics:
                rating = per_metric.get(metric_key)
                if rating is None:
                    continue
                weight = weights.get(metric_key, 1.0)
                if not isinstance(weight, (int, float)) or weight <= 0:
                    continue
                total_weight += float(weight)
                weighted_sum += float(weight) * _color_to_score(rating.color)
            if total_weight > 0:
                family_score = weighted_sum / total_weight
                if family_score >= green_min_score:
                    family_color = "green"
                elif family_score >= yellow_min_score:
                    family_color = "yellow"
                else:
                    family_color = "red"
        else:
            if red_min is not None:
                if red_count >= red_min:
                    family_color = "red"
            elif red_if_any and red_count > 0:
                family_color = "red"
            elif yellow_min is not None and yellow_count >= yellow_min:
                family_color = "yellow"
            elif yellow_if_any and yellow_count > 0:
                family_color = "yellow"

        if family_color == "red":
            red_families.append(label)
        elif family_color == "yellow":
            yellow_families.append(label)

        family_ratings[family_key] = {
            "label": label,
            "color": family_color,
            "metrics": metrics,
            "score": family_score,
            "counts": {"green": green_count, "yellow": yellow_count, "red": red_count},
        }

    if not family_ratings:
        return {}, None, None

    if method == "weighted":
        family_weights = families_cfg.get("weights", {}) if isinstance(families_cfg, dict) else {}
        weighted_sum = 0.0
        total_weight = 0.0
        for family_key, family in family_ratings.items():
            weight = family_weights.get(family_key, 1.0)
            if not isinstance(weight, (int, float)) or weight <= 0:
                continue
            score = family.get("score")
            if score is None:
                score = _color_to_score(family.get("color", "green"))
            total_weight += float(weight)
            weighted_sum += float(weight) * float(score)
        overall_score = weighted_sum / total_weight if total_weight > 0 else None
        if overall_score is None:
            overall_color = "yellow"
            overall_reason = "families: weighted (no scored families)"
        else:
            if overall_score >= green_min_score:
                overall_color = "green"
            elif overall_score >= yellow_min_score:
                overall_color = "yellow"
            else:
                overall_color = "red"
            if red_families:
                overall_reason = f"families: weighted {overall_score:.2f} (red) due to {', '.join(red_families)}"
            elif yellow_families:
                overall_reason = f"families: weighted {overall_score:.2f} (yellow) due to {', '.join(yellow_families)}"
            else:
                overall_reason = f"families: weighted {overall_score:.2f} (green)"

        priority_metrics_cfg = rollup_cfg.get("priority_metrics", {})
        if isinstance(priority_metrics_cfg, dict):
            red_if_red = priority_metrics_cfg.get("red_if_red", [])
            yellow_if_red = priority_metrics_cfg.get("yellow_if_red", [])
            yellow_if_yellow = priority_metrics_cfg.get("yellow_if_yellow", [])

            if isinstance(red_if_red, list) and red_if_red:
                matched = _priority_metric_labels(per_metric, red_if_red, "red")
                if matched:
                    overall_color = "red"
                    overall_reason = f"metrics: priority red due to {', '.join(matched)}"
            if overall_color == "green" and isinstance(yellow_if_red, list) and yellow_if_red:
                matched = _priority_metric_labels(per_metric, yellow_if_red, "red")
                if matched:
                    overall_color = "yellow"
                    overall_reason = f"metrics: priority yellow due to {', '.join(matched)}"
            if overall_color == "green" and isinstance(yellow_if_yellow, list) and yellow_if_yellow:
                matched = _priority_metric_labels(per_metric, yellow_if_yellow, "yellow")
                if matched:
                    overall_color = "yellow"
                    overall_reason = f"metrics: priority yellow due to {', '.join(matched)}"

        priority_families = rollup_cfg.get("priority_families", [])
        if isinstance(priority_families, list) and priority_families:
            priority_red = []
            priority_yellow = []
            for family_key in priority_families:
                family = family_ratings.get(family_key)
                if not isinstance(family, dict):
                    continue
                label = family.get("label", family_key)
                color = family.get("color")
                if color == "red":
                    priority_red.append(label)
                elif color == "yellow":
                    priority_yellow.append(label)
            if priority_red:
                overall_color = "red"
                overall_reason = f"families: priority red due to {', '.join(priority_red)}"
            elif priority_yellow and overall_color == "green":
                overall_color = "yellow"
                overall_reason = f"families: priority yellow due to {', '.join(priority_yellow)}"
    else:
        if red_families:
            overall_color = "red"
            overall_reason = f"families: red due to {', '.join(red_families)}"
        elif yellow_families:
            overall_color = "yellow"
            overall_reason = f"families: yellow due to {', '.join(yellow_families)}"
        else:
            overall_color = "green"
            overall_reason = "families: green (all green)"

    return family_ratings, overall_color, overall_reason


def _priority_metric_labels(
    per_metric: Dict[str, MetricRating],
    metric_keys: List[str],
    color: Color,
) -> List[str]:
    labels: List[str] = []
    for key in metric_keys:
        rating = per_metric.get(key)
        if rating and rating.color == color:
            labels.append(rating.label)
    return labels


def load_thresholds(yaml_path: str) -> Dict[str, Any]:
    with open(yaml_path, "r", encoding="utf-8") as handle:
        return yaml.safe_load(handle) or {}


def evaluate_metrics(
    thresholds: Dict[str, Any],
    measurements: Dict[str, Any],
) -> RatingResult:
    metrics_cfg = thresholds.get("metrics", {})
    overall_cfg = thresholds.get("overall", {})
    acceptable_colors = set(overall_cfg.get("acceptable_colors", ["green"]))

    per_metric: Dict[str, MetricRating] = {}

    for key, cfg in metrics_cfg.items():
        direction = cfg.get("direction", "").lower()
        label = cfg.get("label", key)

        if direction == "composite":
            rating = _evaluate_composite_metric(key, cfg, measurements)
            if rating is not None:
                _apply_message(rating, cfg)
                per_metric[key] = rating
            continue

        if key not in measurements:
            continue

        value = measurements.get(key)
        if value is None:
            continue

        color, reason = _evaluate_simple_metric(direction, cfg, value)
        rating = MetricRating(
            key=key,
            value=value,
            color=color,
            label=label,
            reason=reason,
        )
        _apply_message(rating, cfg)
        per_metric[key] = rating

    hum_rating = per_metric.get("hum_ratio")
    reverb_rating = per_metric.get("reverb_ratio")
    if hum_rating and hum_rating.color == "red" and reverb_rating:
        hum_value = hum_rating.value
        if isinstance(hum_value, (int, float)):
            reason = f"ignored due to hum_ratio red (value {hum_value:.3f})"
        else:
            reason = "ignored due to hum_ratio red"
        per_metric["reverb_ratio"] = MetricRating(
            key=reverb_rating.key,
            value=reverb_rating.value,
            color="green",
            label=reverb_rating.label,
            reason=reason,
            message=reason,
        )

    overall_color, overall_reason = _rollup_overall(overall_cfg, per_metric)
    acceptable = overall_color in acceptable_colors

    return RatingResult(
        per_metric=per_metric,
        overall_color=overall_color,
        overall_reason=overall_reason,
        acceptable=acceptable,
    )


def _evaluate_simple_metric(direction: str, cfg: Dict[str, Any], value: Any) -> Tuple[Color, str]:
    if direction == "lower_is_better":
        green_max = _get_threshold_value(cfg.get("green", {}), "max")
        yellow_max = _get_threshold_value(cfg.get("yellow", {}), "max")
        red_min = _get_threshold_value(cfg.get("red", {}), "min")

        if green_max is not None and value <= green_max:
            return "green", f"value {value:.3f} <= green max {green_max}"
        if yellow_max is not None and value <= yellow_max:
            return "yellow", f"value {value:.3f} <= yellow max {yellow_max}"
        if red_min is not None:
            return "red", f"value {value:.3f} >= red min {red_min}"
        return "red", f"value {value:.3f} above yellow max"

    if direction == "higher_is_better":
        green_min = _get_threshold_value(cfg.get("green", {}), "min")
        yellow_min = _get_threshold_value(cfg.get("yellow", {}), "min")
        red_max = _get_threshold_value(cfg.get("red", {}), "max")

        if green_min is not None and value >= green_min:
            return "green", f"value {value:.3f} >= green min {green_min}"
        if yellow_min is not None and value >= yellow_min:
            return "yellow", f"value {value:.3f} >= yellow min {yellow_min}"
        if red_max is not None:
            return "red", f"value {value:.3f} <= red max {red_max}"
        return "red", f"value {value:.3f} below yellow min"

    if direction == "range":
        green_cfg = cfg.get("green", {})
        green_min = _get_threshold_value(green_cfg, "min")
        green_max = _get_threshold_value(green_cfg, "max")
        if _in_range(value, green_min, green_max):
            return "green", f"value {value:.3f} in green range [{green_min}, {green_max}]"

        yellow_cfg = cfg.get("yellow", [])
        for idx, yellow_range in enumerate(_normalize_ranges(yellow_cfg), start=1):
            y_min = yellow_range.get("min")
            y_max = yellow_range.get("max")
            if _in_range(value, y_min, y_max):
                return "yellow", f"value {value:.3f} in yellow range {idx} [{y_min}, {y_max}]"

        red_cfg = cfg.get("red", [])
        for idx, red_rule in enumerate(_normalize_ranges(red_cfg), start=1):
            r_min = red_rule.get("min")
            r_max = red_rule.get("max")
            if _in_range(value, r_min, r_max):
                return "red", f"value {value:.3f} in red range {idx} [{r_min}, {r_max}]"
            if r_min is not None and value >= r_min:
                return "red", f"value {value:.3f} >= red min {r_min}"
            if r_max is not None and value <= r_max:
                return "red", f"value {value:.3f} <= red max {r_max}"

        return "red", f"value {value:.3f} outside green/yellow ranges"

    return "yellow", f"unsupported direction '{direction}'"


def _apply_message(rating: MetricRating, cfg: Dict[str, Any]) -> None:
    if rating.color not in ("yellow", "red"):
        return
    if not isinstance(cfg, dict):
        return
    messages = cfg.get("messages", {})
    if not isinstance(messages, dict):
        return
    template = _select_message_template(messages.get(rating.color), rating, cfg)
    if not template:
        return
    rating.message = _format_message(template, rating, cfg)


def _select_message_template(template: Any, rating: MetricRating, cfg: Dict[str, Any]) -> Optional[str]:
    if isinstance(template, dict):
        direction = str(cfg.get("direction", "")).lower()
        if direction == "range":
            value = rating.value
            green_min = _range_value(cfg.get("green"), "min")
            green_max = _range_value(cfg.get("green"), "max")
            if value is not None and green_min is not None and value < green_min:
                return template.get("low") or template.get("below") or template.get("default") or template.get("message")
            if value is not None and green_max is not None and value > green_max:
                return template.get("high") or template.get("above") or template.get("default") or template.get("message")
        return template.get("default") or template.get("message")
    if isinstance(template, str):
        return template
    return None


def _format_message(template: str, rating: MetricRating, cfg: Dict[str, Any]) -> str:
    context = _message_context(rating, cfg)
    return template.format_map(_SafeDict(context))


def _message_context(rating: MetricRating, cfg: Dict[str, Any]) -> Dict[str, Any]:
    unit = cfg.get("unit", "")
    value = rating.value
    return {
        "value": value,
        "value_text": _format_value(value, unit),
        "unit": unit,
        "label": cfg.get("label", rating.key),
        "green_min": _range_value(cfg.get("green"), "min"),
        "green_max": _range_value(cfg.get("green"), "max"),
        "yellow_min": _range_value(cfg.get("yellow"), "min"),
        "yellow_max": _range_value(cfg.get("yellow"), "max"),
        "red_min": _range_value(cfg.get("red"), "min"),
        "red_max": _range_value(cfg.get("red"), "max"),
    }


def _format_value(value: Any, unit: str) -> str:
    if value is None:
        return ""
    if isinstance(value, (int, float)):
        if unit == "Hz":
            return f"{value:.0f}"
        if unit == "%":
            return f"{value:.2f}"
        return f"{value:.2f}"
    return str(value)


def _range_value(cfg: Any, key: str) -> Optional[float]:
    if isinstance(cfg, dict):
        return cfg.get(key)
    if isinstance(cfg, list) and cfg:
        entry = cfg[0]
        if isinstance(entry, dict):
            return entry.get(key)
    return None


class _SafeDict(dict):
    def __missing__(self, key: str) -> str:
        return "{" + key + "}"


def _evaluate_composite_metric(
    key: str,
    cfg: Dict[str, Any],
    measurements: Dict[str, Any],
) -> Optional[MetricRating]:
    label = cfg.get("label", key)
    inputs = list((cfg.get("inputs") or {}).keys())
    missing_inputs = [name for name in inputs if measurements.get(name) is None]

    if inputs and len(missing_inputs) == len(inputs):
        return None

    logic = cfg.get("logic", [])
    for rule in logic:
        color = rule.get("color")
        if "any" in rule:
            matched, reason = _evaluate_conditions(rule["any"], measurements, require_all=False)
            if matched:
                return MetricRating(key=key, value=None, color=color, label=label, reason=reason)
        if "all" in rule:
            matched, reason = _evaluate_conditions(rule["all"], measurements, require_all=True)
            if matched:
                return MetricRating(key=key, value=None, color=color, label=label, reason=reason)

    if missing_inputs:
        reason = f"missing inputs: {', '.join(missing_inputs)}"
    else:
        reason = "no rule matched; default"
    return MetricRating(key=key, value=None, color="yellow", label=label, reason=reason)


def _evaluate_conditions(
    conditions: List[Dict[str, Any]],
    measurements: Dict[str, Any],
    require_all: bool,
) -> Tuple[bool, str]:
    results = []
    matched_conditions = []
    missing = []

    for cond in conditions:
        metric = cond.get("metric")
        op = cond.get("op")
        expected = cond.get("value")
        actual = measurements.get(metric)
        if actual is None:
            missing.append(metric)
            results.append(False)
            continue
        passed = _compare(actual, op, expected)
        results.append(passed)
        if passed:
            matched_conditions.append(f"{metric} {op} {expected} (actual {actual:.3f})")

    if require_all:
        matched = all(results) if results else False
        reason = "matched all: " + ", ".join(matched_conditions) if matched_conditions else "matched all"
    else:
        matched = any(results)
        reason = "matched any: " + ", ".join(matched_conditions) if matched_conditions else "matched any"

    if matched:
        return True, reason

    if missing:
        return False, f"missing inputs: {', '.join(missing)}"

    return False, "no rule matched"


def _compare(actual: Any, op: str, expected: Any) -> bool:
    if op == ">":
        return actual > expected
    if op == ">=":
        return actual >= expected
    if op == "<":
        return actual < expected
    if op == "<=":
        return actual <= expected
    if op == "==":
        return actual == expected
    return False


def _color_to_score(color: Color) -> float:
    if color == "green":
        return 1.0
    if color == "yellow":
        return 0.6
    return 0.0


def _rollup_overall(overall_cfg: Dict[str, Any], per_metric: Dict[str, MetricRating]) -> Tuple[Color, str]:
    rollup = overall_cfg.get("rollup", "worst_case")
    colors = [rating.color for rating in per_metric.values()]
    red_metrics = [key for key, rating in per_metric.items() if rating.color == "red"]
    yellow_metrics = [key for key, rating in per_metric.items() if rating.color == "yellow"]

    if rollup != "worst_case":
        return "yellow", f"rollup '{rollup}' not implemented; default yellow"

    if red_metrics:
        return "red", f"worst_case: red due to {', '.join(red_metrics)}"
    if yellow_metrics:
        return "yellow", f"worst_case: yellow due to {', '.join(yellow_metrics)}"
    if colors:
        return "green", "worst_case: green (all green)"
    return "yellow", "worst_case: yellow (no rated metrics)"


def _get_threshold_value(cfg: Dict[str, Any], key: str) -> Optional[float]:
    if isinstance(cfg, dict):
        return cfg.get(key)
    return None


def _normalize_ranges(cfg: Any) -> List[Dict[str, Any]]:
    if isinstance(cfg, list):
        return cfg
    if isinstance(cfg, dict):
        return [cfg]
    return []


def _in_range(value: float, min_value: Optional[float], max_value: Optional[float]) -> bool:
    if min_value is not None and value < min_value:
        return False
    if max_value is not None and value > max_value:
        return False
    return True
