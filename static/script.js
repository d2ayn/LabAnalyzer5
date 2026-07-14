let chart = null;


function parseValues(text) {
    return text
        .split(/[\n,]+/)
        .map(value => value.trim())
        .filter(value => value !== "")
        .map(value => Number(value));
}


function loadExample() {
    document.getElementById("experimentType").value = "ph";

    document.getElementById("values").value = [
        "4.21",
        "4.24",
        "4.28",
        "4.31",
        "15.50",
        "4.35"
    ].join("\n");
}


function resetData() {
    document.getElementById("values").value = "";

    document.getElementById("result").innerHTML = `
        <div class="empty-state">
            <div class="empty-icon">⌁</div>
            <p>데이터를 입력한 뒤 분석 버튼을 눌러주세요.</p>
        </div>
    `;

    if (chart) {
        chart.destroy();
        chart = null;
    }
}


async function analyze() {
    const text = document.getElementById("values").value;
    const experiment = document.getElementById("experimentType").value;
    const analyzeButton = document.getElementById("analyzeButton");

    const values = parseValues(text);

    if (values.length === 0) {
        alert("분석할 측정값을 입력해주세요.");
        return;
    }

    if (values.some(value => Number.isNaN(value))) {
        alert("숫자가 아닌 값이 포함되어 있습니다.");
        return;
    }

    analyzeButton.disabled = true;
    analyzeButton.textContent = "분석 중...";

    try {
        const response = await fetch("/analyze", {
            method: "POST",

            headers: {
                "Content-Type": "application/json"
            },

            body: JSON.stringify({
                values: values,
                experiment: experiment
            })
        });

        const responseText = await response.text();

        if (!responseText) {
            throw new Error(
                "서버가 빈 응답을 보냈습니다. Flask 터미널의 오류를 확인해주세요."
            );
        }

        let result;

        try {
            result = JSON.parse(responseText);
        } catch {
            throw new Error(
                `서버 응답을 JSON으로 읽지 못했습니다: ${responseText}`
            );
        }

        if (!response.ok || result.error) {
            throw new Error(
                result.error || "데이터 분석 중 오류가 발생했습니다."
            );
        }

        displayResult(result);
        drawChart(values, result);

    } catch (error) {
        alert(error.message);
        console.error(error);

    } finally {
        analyzeButton.disabled = false;
        analyzeButton.textContent = "데이터 분석 시작";
    }
}


function displayResult(result) {
    const outlierText = result.outliers.length > 0
        ? result.outliers.join(", ")
        : "없음";

    const deductionHtml = result.deduction_reasons.length > 0
        ? result.deduction_reasons
            .map(reason => `<li>${escapeHtml(reason)}</li>`)
            .join("")
        : "<li>감점 항목이 없습니다.</li>";

    const warningHtml = result.warnings
        .map(warning => `<li>${escapeHtml(warning)}</li>`)
        .join("");

    const iqrHtml = result.iqr
        ? `
            <div class="detail-grid">
                <div>
                    <span>제1사분위수</span>
                    <strong>${result.iqr.q1}</strong>
                </div>

                <div>
                    <span>제3사분위수</span>
                    <strong>${result.iqr.q3}</strong>
                </div>

                <div>
                    <span>IQR</span>
                    <strong>${result.iqr.iqr}</strong>
                </div>

                <div>
                    <span>정상 범위</span>
                    <strong>
                        ${result.iqr.lower_limit}
                        ~
                        ${result.iqr.upper_limit}
                    </strong>
                </div>
            </div>
        `
        : `
            <p class="small-note">
                통계적 이상값 판정을 위해서는 4개 이상의 데이터가 필요합니다.
            </p>
        `;

    const qualityClass = getQualityClass(result.quality.level);

    document.getElementById("result").innerHTML = `
        <div class="quality-panel ${qualityClass}">
            <div>
                <span class="quality-label">데이터 품질</span>
                <h3>${escapeHtml(result.quality.level)}</h3>
                <p>${escapeHtml(result.quality.message)}</p>
            </div>

            <div class="score-box">
                <strong>${result.score}</strong>
                <span>점</span>
            </div>
        </div>

        <div class="summary-grid">
            <div class="summary-item">
                <span>실험 종류</span>
                <strong>${escapeHtml(result.experiment)}</strong>
            </div>

            <div class="summary-item">
                <span>데이터 수</span>
                <strong>${result.count}개</strong>
            </div>

            <div class="summary-item">
                <span>평균</span>
                <strong>${result.average}</strong>
            </div>

            <div class="summary-item">
                <span>최댓값</span>
                <strong>${result.max}</strong>
            </div>

            <div class="summary-item">
                <span>최솟값</span>
                <strong>${result.min}</strong>
            </div>

            <div class="summary-item">
                <span>이상값 후보</span>
                <strong>${escapeHtml(outlierText)}</strong>
            </div>
        </div>

        <div class="analysis-section">
            <h3>자동 진단</h3>
            <ul class="diagnosis-list">
                ${warningHtml}
            </ul>
        </div>

        <div class="analysis-section">
            <h3>신뢰도 점수 산정 근거</h3>
            <ul class="deduction-list">
                ${deductionHtml}
            </ul>
        </div>

        <div class="analysis-section">
            <h3>IQR 분석 정보</h3>
            ${iqrHtml}
        </div>
    `;
}


function drawChart(values, result) {
    const canvas = document.getElementById("dataChart");
    const context = canvas.getContext("2d");

    const outlierIndexes = new Set(result.outlier_indexes);
    const rangeErrorIndexes = new Set(result.range_error_indexes);

    const pointColors = values.map((_, index) => {
        if (rangeErrorIndexes.has(index)) {
            return "#f59e0b";
        }

        if (outlierIndexes.has(index)) {
            return "#ef4444";
        }

        return "#2563eb";
    });

    const pointRadii = values.map((_, index) => {
        if (
            rangeErrorIndexes.has(index)
            || outlierIndexes.has(index)
        ) {
            return 7;
        }

        return 5;
    });

    if (chart) {
        chart.destroy();
    }

    chart = new Chart(context, {
        type: "line",

        data: {
            labels: values.map((_, index) => index + 1),

            datasets: [
                {
                    label: "측정값",
                    data: values,
                    borderColor: "#2563eb",
                    backgroundColor: "rgba(37, 99, 235, 0.12)",
                    pointBackgroundColor: pointColors,
                    pointBorderColor: pointColors,
                    pointRadius: pointRadii,
                    pointHoverRadius: 9,
                    borderWidth: 2.5,
                    tension: 0.18,
                    fill: true
                }
            ]
        },

        options: {
            responsive: true,
            maintainAspectRatio: false,

            scales: {
                x: {
                    title: {
                        display: true,
                        text: "측정 순서"
                    }
                },

                y: {
                    title: {
                        display: true,
                        text: "측정값"
                    }
                }
            }
        }
    });
}


function getQualityClass(level) {
    if (level === "양호") {
        return "quality-good";
    }

    if (level === "보통") {
        return "quality-normal";
    }

    return "quality-warning";
}


function escapeHtml(value) {
    return String(value)
        .replaceAll("&", "&amp;")
        .replaceAll("<", "&lt;")
        .replaceAll(">", "&gt;")
        .replaceAll('"', "&quot;")
        .replaceAll("'", "&#039;");
}