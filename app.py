from flask import Flask, request, jsonify
from flask_cors import CORS
import pickle
import numpy as np
import os
from datetime import datetime
from model import train_and_save_model

app = Flask(__name__)
CORS(app)

MODEL_PATH = "addiction_model.pkl"

# Train model if not exists
if not os.path.exists(MODEL_PATH):
    print("Training model...")
    train_and_save_model(MODEL_PATH)
    print("Model trained and saved.")

# Load model
with open(MODEL_PATH, "rb") as f:
    model_data = pickle.load(f)

model  = model_data["model"]
scaler = model_data["scaler"]
label_map = {0: "Low", 1: "Medium", 2: "High"}

# Global store for latest real phone data
latest_phone_data = None
phone_data_history = []   # stores last 7 days of readings


# ─────────────────────────────────────────────
#  HELPERS
# ─────────────────────────────────────────────

def get_interventions(level):
    if level == "High":
        return [
            "🚫 App blocking enabled for social media",
            "⏰ Mandatory 30-minute break every 2 hours",
            "🌙 Night mode: No apps after 10 PM",
            "🧘 Daily screen-free meditation reminder",
            "📊 Weekly usage report recommended",
        ]
    elif level == "Medium":
        return [
            "⚠️ Warning notifications for excessive usage",
            "☕ Break reminder every 3 hours",
            "🌙 Night usage alert after 11 PM",
            "📱 App usage limit suggestions",
        ]
    else:
        return [
            "✅ Your usage is healthy — keep it up!",
            "📅 Continue tracking to maintain balance",
            "💡 Tip: Schedule phone-free time daily",
        ]


def run_prediction(data):
    screen_time           = float(data.get("screen_time", 0))
    app_opens             = float(data.get("app_opens", 0))
    night_usage           = float(data.get("night_usage", 0))
    social_media_time     = float(data.get("social_media_time", 0))
    notifications_checked = float(data.get("notifications_checked", 0))
    longest_session       = float(data.get("longest_session", 0))

    features        = np.array([[screen_time, app_opens, night_usage,
                                  social_media_time, notifications_checked,
                                  longest_session]])
    features_scaled = scaler.transform(features)
    prediction      = model.predict(features_scaled)[0]
    probabilities   = model.predict_proba(features_scaled)[0]

    level      = label_map[prediction]
    confidence = round(float(max(probabilities)) * 100, 1)
    risk_score = int(min(100,
        (screen_time / 12 * 40) +
        (night_usage / 4 * 25) +
        (social_media_time / 6 * 20) +
        (app_opens / 100 * 15)
    ))

    return {
        "addiction_level": level,
        "confidence":      confidence,
        "risk_score":      risk_score,
        "probabilities": {
            "Low":    round(float(probabilities[0]) * 100, 1),
            "Medium": round(float(probabilities[1]) * 100, 1),
            "High":   round(float(probabilities[2]) * 100, 1),
        },
        "interventions": get_interventions(level),
        "analysis": {
            "screen_time_status":   "High"      if screen_time > 6    else "Moderate" if screen_time > 3    else "Normal",
            "night_usage_status":   "Concerning" if night_usage > 1   else "Normal",
            "social_media_status":  "Excessive"  if social_media_time > 3 else "Moderate" if social_media_time > 1.5 else "Normal",
        },
    }


# ─────────────────────────────────────────────
#  EXISTING ENDPOINTS
# ─────────────────────────────────────────────

@app.route("/predict", methods=["POST"])
def predict():
    """Manual input prediction (from frontend form)."""
    try:
        data   = request.get_json()
        result = run_prediction(data)
        result["success"] = True
        result["source"]  = "manual"
        return jsonify(result)
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 400


@app.route("/health", methods=["GET"])
def health():
    return jsonify({
        "status":      "running",
        "model":       "Random Forest Classifier",
        "phone_connected": latest_phone_data is not None,
        "last_sync":   latest_phone_data.get("timestamp") if latest_phone_data else None,
    })


@app.route("/stats", methods=["GET"])
def stats():
    """Return weekly stats — real if available, demo otherwise."""
    if phone_data_history:
        return jsonify({"weekly_usage": phone_data_history, "source": "real"})

    # Demo fallback
    weekly = [
        {"day": "Mon", "hours": 4.2, "level": "Low"},
        {"day": "Tue", "hours": 5.8, "level": "Medium"},
        {"day": "Wed", "hours": 7.1, "level": "High"},
        {"day": "Thu", "hours": 6.5, "level": "Medium"},
        {"day": "Fri", "hours": 8.3, "level": "High"},
        {"day": "Sat", "hours": 9.1, "level": "High"},
        {"day": "Sun", "hours": 3.9, "level": "Low"},
    ]
    return jsonify({"weekly_usage": weekly, "source": "demo"})


# ─────────────────────────────────────────────
#  NEW REAL-TIME PHONE ENDPOINTS
# ─────────────────────────────────────────────

@app.route("/receive_phone_data", methods=["POST"])
def receive_phone_data():
    """
    Called by android_bridge.py every 30 minutes.
    Receives real phone usage data and auto-predicts.
    """
    global latest_phone_data, phone_data_history

    try:
        data = request.get_json()
        if not data:
            return jsonify({"success": False, "error": "No data received"}), 400

        # Add timestamp
        data["timestamp"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        # Save as latest
        latest_phone_data = data

        # Add to history (keep last 7 readings)
        result = run_prediction(data)
        history_entry = {
            "day":       datetime.now().strftime("%a"),
            "hours":     data.get("screen_time", 0),
            "level":     result["addiction_level"],
            "timestamp": data["timestamp"],
        }
        phone_data_history.append(history_entry)
        if len(phone_data_history) > 7:
            phone_data_history.pop(0)

        print(f"[{data['timestamp']}] 📱 Phone data received → "
              f"{result['addiction_level']} addiction "
              f"(risk: {result['risk_score']}/100)")

        return jsonify({
            "success":    True,
            "received":   data["timestamp"],
            "prediction": result["addiction_level"],
            "risk_score": result["risk_score"],
        })

    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 400


@app.route("/latest_data", methods=["GET"])
def latest_data():
    """
    Frontend polls this every 30 minutes to get the
    latest real phone data and auto-fill the form.
    """
    if latest_phone_data:
        result = run_prediction(latest_phone_data)
        return jsonify({
            "success":   True,
            "data":      latest_phone_data,
            "result":    result,
            "source":    "real_phone",
            "timestamp": latest_phone_data.get("timestamp"),
        })
    return jsonify({
        "success": False,
        "error":   "No phone data yet. Run android_bridge.py to connect your phone.",
    })


@app.route("/history", methods=["GET"])
def history():
    """Returns all historical readings from phone."""
    return jsonify({
        "success": True,
        "history": phone_data_history,
        "total":   len(phone_data_history),
    })


if __name__ == "__main__":
    print("=" * 50)
    print("  DigitDetox Backend Running")
    print("  Manual API  : http://localhost:5000/predict")
    print("  Phone API   : http://localhost:5000/receive_phone_data")
    print("  Live Data   : http://localhost:5000/latest_data")
    print("=" * 50)
    app.run(debug=True, port=5000)
