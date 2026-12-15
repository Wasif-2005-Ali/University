import os
import joblib
import pandas as pd
from flask import Flask, render_template, request

app = Flask(__name__)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
MODEL_PATH = os.path.join(BASE_DIR, "model", "model.joblib")

bundle = joblib.load(MODEL_PATH)
model = bundle["model"]
accuracy = bundle["accuracy"]

@app.route("/", methods=["GET", "POST"])
def home():
    result = None
    error = None
    inputs = None

    if request.method == "POST":
        try:
            sweetness = float(request.form.get("sweetness", ""))
            sourness = float(request.form.get("sourness", ""))
            weight_g = float(request.form.get("weight_g", ""))

            if (
                0 <= sweetness <= 10
                and 0 <= sourness <= 10
                and 50 <= weight_g <= 300
            ):
                sample = pd.DataFrame({
                    "sweetness": [sweetness],
                    "sourness": [sourness],
                    "weight_g": [weight_g],
                })
                result = model.predict(sample)[0]
                inputs = {
                    "sweetness": sweetness,
                    "sourness": sourness,
                    "weight_g": weight_g,
                }
            else:
                error = "Invalid input: ratings must be 0-10 and weight must be 50-300 g."
        except ValueError:
            error = "Invalid input: please enter valid numeric values."

    return render_template(
        "index.html",
        result=result,
        error=error,
        inputs=inputs,
        accuracy=accuracy,
    )


if __name__ == "__main__":
    app.run()