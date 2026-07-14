from flask import Flask, jsonify, render_template, request

from analyzer import analyze_data

app = Flask(__name__)


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/analyze", methods=["POST"])
def analyze():
    try:
        request_data = request.get_json(silent=True)

        if request_data is None:
            return jsonify({
                "error": "JSON 데이터를 읽지 못했습니다."
            }), 400

        values = request_data.get("values", [])
        experiment = request_data.get("experiment", "general")

        result = analyze_data(values, experiment)

        return jsonify(result)

    except Exception as error:
        print("분석 중 서버 오류:", error)

        return jsonify({
            "error": f"서버 오류가 발생했습니다: {str(error)}"
        }), 500


if __name__ == "__main__":
    print("ChemGuard 서버 시작")
    app.run(debug=True)