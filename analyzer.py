from statistics import median


EXPERIMENT_NAMES = {
    "ph": "산·염기 적정 pH",
    "orp": "산화·환원 적정 ORP",
    "conductivity": "전도도",
    "general": "일반 실험 데이터",
}


def calculate_quartile(sorted_values, position):
    """
    정렬된 데이터에서 사분위수를 계산한다.
    position은 0부터 1 사이의 값이다.
    """
    if len(sorted_values) == 1:
        return sorted_values[0]

    index = (len(sorted_values) - 1) * position
    lower_index = int(index)
    upper_index = min(lower_index + 1, len(sorted_values) - 1)
    weight = index - lower_index

    return (
        sorted_values[lower_index] * (1 - weight)
        + sorted_values[upper_index] * weight
    )


def detect_range_errors(values, experiment):
    """
    실험 종류에 따라 명백한 입력 범위 오류를 찾는다.
    """
    errors = []
    error_indexes = []

    for index, value in enumerate(values):
        if experiment == "ph" and not 0 <= value <= 14:
            errors.append(
                f"{index + 1}번째 값 {value}은 pH의 일반적인 범위인 "
                f"0~14를 벗어났습니다."
            )
            error_indexes.append(index)

        elif experiment == "conductivity" and value < 0:
            errors.append(
                f"{index + 1}번째 값 {value}은 음수입니다. "
                f"전도도 값은 일반적으로 0 이상이어야 합니다."
            )
            error_indexes.append(index)

    return errors, error_indexes


def detect_outliers(values, excluded_indexes=None):
    """
    IQR 방식을 이용해 이상값 후보를 탐지한다.
    명백한 입력 범위 오류로 판정된 값은 통계 계산에서 제외한다.
    """
    if excluded_indexes is None:
        excluded_indexes = []

    valid_items = [
        (index, value)
        for index, value in enumerate(values)
        if index not in excluded_indexes
    ]

    if len(valid_items) < 4:
        return [], [], None

    valid_values = sorted(value for _, value in valid_items)

    q1 = calculate_quartile(valid_values, 0.25)
    q3 = calculate_quartile(valid_values, 0.75)
    iqr = q3 - q1

    lower_limit = q1 - 1.5 * iqr
    upper_limit = q3 + 1.5 * iqr

    outliers = []
    outlier_indexes = []

    for index, value in valid_items:
        if value < lower_limit or value > upper_limit:
            outliers.append(value)
            outlier_indexes.append(index)

    iqr_information = {
        "q1": round(q1, 3),
        "q3": round(q3, 3),
        "iqr": round(iqr, 3),
        "lower_limit": round(lower_limit, 3),
        "upper_limit": round(upper_limit, 3),
    }

    return outliers, outlier_indexes, iqr_information


def detect_sudden_changes(values, experiment, excluded_indexes=None):
    """
    인접 데이터 간 변화가 지나치게 큰 지점을 재확인 대상으로 표시한다.

    적정 실험에서는 실제 당량점 부근에서도 급격한 변화가 나타날 수 있으므로
    오류로 확정하지 않고 '급격한 변화 구간'으로만 안내한다.
    """
    if excluded_indexes is None:
        excluded_indexes = []

    if len(values) < 3:
        return []

    differences = []

    for index in range(1, len(values)):
        if index in excluded_indexes or index - 1 in excluded_indexes:
            continue

        difference = abs(values[index] - values[index - 1])
        differences.append(difference)

    if len(differences) < 2:
        return []

    typical_difference = median(differences)

    if typical_difference == 0:
        threshold = max(differences) * 0.5
    else:
        threshold = typical_difference * 5

    sudden_changes = []

    for index in range(1, len(values)):
        if index in excluded_indexes or index - 1 in excluded_indexes:
            continue

        difference = abs(values[index] - values[index - 1])

        if threshold > 0 and difference > threshold:
            if experiment in {"ph", "orp"}:
                message = (
                    f"{index}번째 값과 {index + 1}번째 값 사이에서 "
                    f"{round(difference, 3)}만큼 급격한 변화가 나타났습니다. "
                    f"적정의 당량점 부근일 수도 있으므로 원본 기록과 함께 확인해야 합니다."
                )
            else:
                message = (
                    f"{index}번째 값과 {index + 1}번째 값 사이에서 "
                    f"{round(difference, 3)}만큼 급격한 변화가 나타났습니다. "
                    f"입력 실수 또는 측정 오류 여부를 확인해야 합니다."
                )

            sudden_changes.append({
                "index": index,
                "difference": round(difference, 3),
                "message": message,
            })

    return sudden_changes


def calculate_score(
    value_count,
    range_error_count,
    outlier_count,
    sudden_change_count,
):
    """
    데이터 품질 점수를 계산한다.

    범위 오류는 명백한 입력 문제이므로 크게 감점하고,
    이상값과 급격한 변화는 재확인이 필요한 값이므로 다르게 감점한다.
    """
    score = 100
    deduction_reasons = []

    if value_count < 5:
        score -= 10
        deduction_reasons.append("데이터 개수가 5개 미만이어서 10점 감점")

    if range_error_count > 0:
        deduction = range_error_count * 15
        score -= deduction
        deduction_reasons.append(
            f"입력 범위 오류 {range_error_count}개로 {deduction}점 감점"
        )

    if outlier_count > 0:
        deduction = outlier_count * 7
        score -= deduction
        deduction_reasons.append(
            f"통계적 이상값 {outlier_count}개로 {deduction}점 감점"
        )

    if sudden_change_count > 0:
        deduction = sudden_change_count * 3
        score -= deduction
        deduction_reasons.append(
            f"급격한 변화 구간 {sudden_change_count}개로 {deduction}점 감점"
        )

    return max(score, 0), deduction_reasons


def create_quality_evaluation(
    score,
    range_error_count,
    outlier_count,
    sudden_change_count,
):
    if range_error_count > 0:
        return {
            "level": "주의",
            "message": (
                "입력 가능한 범위를 벗어난 값이 발견되었습니다. "
                "원본 실험 기록을 다시 확인해야 합니다."
            ),
        }

    if score >= 90:
        level = "양호"
    elif score >= 70:
        level = "보통"
    else:
        level = "재검토 필요"

    if outlier_count == 0 and sudden_change_count == 0:
        message = (
            "뚜렷한 입력 오류나 이상값이 발견되지 않았습니다. "
            "다만 이 점수는 데이터의 화학적 타당성을 완전히 보장하지는 않습니다."
        )
    elif outlier_count > 0:
        message = (
            "다른 측정값의 분포에서 크게 벗어난 값이 발견되었습니다. "
            "해당 값을 임의로 삭제하지 말고 원본 기록과 실험 조건을 다시 확인해야 합니다."
        )
    else:
        message = (
            "급격한 변화 구간이 발견되었습니다. 적정 실험의 실제 변화일 수도 있으므로 "
            "당량점 여부와 입력 오류 가능성을 함께 검토해야 합니다."
        )

    return {
        "level": level,
        "message": message,
    }


def analyze_data(values, experiment="general"):
    if not isinstance(values, list):
        return {
            "error": "데이터 형식이 올바르지 않습니다."
        }

    if len(values) == 0:
        return {
            "error": "분석할 측정값이 없습니다."
        }

    try:
        numeric_values = [float(value) for value in values]
    except (TypeError, ValueError):
        return {
            "error": "숫자가 아닌 값이 포함되어 있습니다."
        }

    average = sum(numeric_values) / len(numeric_values)
    maximum = max(numeric_values)
    minimum = min(numeric_values)

    range_errors, range_error_indexes = detect_range_errors(
        numeric_values,
        experiment,
    )

    outliers, outlier_indexes, iqr_information = detect_outliers(
        numeric_values,
        range_error_indexes,
    )

    excluded_indexes = list(set(range_error_indexes + outlier_indexes))

    sudden_changes = detect_sudden_changes(
        numeric_values,
        experiment,
        excluded_indexes,
    )

    score, deduction_reasons = calculate_score(
        value_count=len(numeric_values),
        range_error_count=len(range_errors),
        outlier_count=len(outliers),
        sudden_change_count=len(sudden_changes),
    )

    quality = create_quality_evaluation(
        score=score,
        range_error_count=len(range_errors),
        outlier_count=len(outliers),
        sudden_change_count=len(sudden_changes),
    )

    warning_messages = []

    warning_messages.extend(range_errors)

    for index, value in zip(outlier_indexes, outliers):
        warning_messages.append(
            f"{index + 1}번째 값 {value}은 다른 데이터의 분포에서 크게 벗어나 "
            f"이상값 후보로 탐지되었습니다."
        )

    warning_messages.extend(
        change["message"] for change in sudden_changes
    )

    if not warning_messages:
        warning_messages.append(
            "현재 설정된 기준에서 입력 오류나 이상값이 발견되지 않았습니다."
        )

    return {
        "experiment": EXPERIMENT_NAMES.get(
            experiment,
            EXPERIMENT_NAMES["general"],
        ),
        "count": len(numeric_values),
        "average": round(average, 3),
        "max": maximum,
        "min": minimum,
        "outliers": outliers,
        "outlier_indexes": outlier_indexes,
        "range_error_indexes": range_error_indexes,
        "sudden_changes": sudden_changes,
        "score": score,
        "deduction_reasons": deduction_reasons,
        "warnings": warning_messages,
        "quality": quality,
        "iqr": iqr_information,
    }