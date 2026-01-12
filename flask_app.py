from flask import Flask, request, jsonify, render_template
from datetime import datetime, timedelta
import mysql.connector
import pandas as pd
from sklearn.linear_model import LinearRegression

# ============================
# DB CONFIG
# ============================
db_config = {
    'user': 'd3nd1RH',
    'password': 'adminku123',
    'host': 'd3nd1RH.mysql.pythonanywhere-services.com',
    'database': 'd3nd1RH$default'
}

# ============================
# TIME HELPER (GMT+7 ONLY)
# ============================
def now_gmt7():
    return datetime.utcnow() + timedelta(hours=7)

def get_db():
    return mysql.connector.connect(**db_config)

# ============================
# Flask App
# ============================
app = Flask(__name__)

# ============================
# WEBSITE HOME
# ============================
@app.route("/")
def home():
    return render_template("index.html")

# ============================
# API TIME
# ============================
@app.route("/api/time")
def api_time():
    now = now_gmt7()
    return jsonify({
        "datetime": now.strftime("%Y-%m-%d %H:%M:%S"),
        "timezone": "GMT+7"
    })

# ============================
# POST DATA IoT
# ============================
@app.route("/api/post/data", methods=["POST"])
def api_post():
    try:
        data = request.get_json(force=True)

        conn = get_db()
        cursor = conn.cursor()

        cursor.execute("""
            INSERT INTO dendi_table (device, suhu, kelembapan, created_at)
            VALUES (%s, %s, %s, %s)
        """, (
            data.get("device"),
            float(data.get("suhu")),
            float(data.get("kelembapan")),
            datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")
        ))

        conn.commit()
        cursor.close()
        conn.close()

        return jsonify({"status": "success"}), 201

    except Exception as e:
        return jsonify({"status": "error", "detail": str(e)}), 500

# ============================
# GET DATA BY DEVICE
# ============================
@app.route("/api/get/data/<device>")
def get_data(device):
    conn = get_db()
    cursor = conn.cursor(dictionary=True)

    cursor.execute("""
        SELECT device, suhu, kelembapan, created_at
        FROM dendi_table
        WHERE device = %s
        ORDER BY created_at DESC
    """, (device,))

    rows = cursor.fetchall()
    cursor.close()
    conn.close()

    # ============================
    # CONVERT UTC → GMT+7 (AMAN)
    # ============================
    for r in rows:
        if isinstance(r["created_at"], datetime):
            r["created_at"] = (
                r["created_at"] + timedelta(hours=7)
            ).strftime("%Y-%m-%d %H:%M:%S")

    return jsonify(rows)


# ============================
# ML STATUS
# ============================
@app.route("/api/ml/status")
def ml_status():
    return jsonify({
        "ml_service": "online",
        "time": now_gmt7().strftime("%Y-%m-%d %H:%M:%S"),
        "timezone": "GMT+7"
    })

# ============================
# ML PREDICTION BY DEVICE
# ============================
@app.route("/api/ml/predict/<device>")
def ml_predict(device):
    try:
        conn = get_db()
        cursor = conn.cursor(dictionary=True)

        cursor.execute("""
            SELECT suhu, kelembapan, created_at
            FROM dendi_table
            WHERE device = %s
            AND suhu IS NOT NULL
            AND kelembapan IS NOT NULL
            ORDER BY created_at ASC
        """, (device,))

        rows = cursor.fetchall()
        cursor.close()
        conn.close()

        if len(rows) < 5:
            return jsonify({
                "status": "error",
                "message": "Data tidak cukup (minimal 5 data)"
            }), 400

        # ============================
        # PREPROCESSING
        # ============================
        df = pd.DataFrame(rows)
        df["created_at"] = pd.to_datetime(df["created_at"])
        df["timestamp"] = df["created_at"].apply(lambda x: int(x.timestamp()))

        X = df[["timestamp"]].values
        y_suhu = df["suhu"].astype(float).values
        y_hum = df["kelembapan"].astype(float).values

        # ============================
        # TRAIN MODEL
        # ============================
        model_suhu = LinearRegression().fit(X, y_suhu)
        model_hum = LinearRegression().fit(X, y_hum)

        # ============================
        # MULTI STEP PREDICTION (GMT+7)
        # ============================
        base_time = now_gmt7()
        steps = [10, 30, 60]

        predictions = []

        for m in steps:
            future_time = base_time + timedelta(minutes=m)
            future_ts = int(future_time.timestamp())

            predictions.append({
                "minutes_ahead": m,
                "time": future_time.strftime("%Y-%m-%d %H:%M:%S"),
                "timezone": "GMT+7",
                "suhu": round(float(model_suhu.predict([[future_ts]])[0]), 2),
                "kelembapan": round(float(model_hum.predict([[future_ts]])[0]), 2)
            })

        return jsonify({
            "device": device,
            "model": "Linear Regression",
            "last_data_time": df["created_at"].iloc[-1].strftime("%Y-%m-%d %H:%M:%S"),
            "timezone": "GMT+7",
            "predictions": predictions,
            "status": "OK"
        })

    except Exception as e:
        return jsonify({
            "status": "ML ERROR",
            "detail": str(e)
        }), 500
