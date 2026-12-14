"""Week 4 Day 3 challenge: Flask + AWS Polly API, deployed to ECS Fargate.

Endpoints
  GET  /health         health check used by ECS and by curl
  GET  /api/voices     voices this API allows
  POST /api/generate   {"text": "...", "voiceId": "Joanna"} -> base64 MP3

AWS credentials: none are baked into the image or the task definition.
On ECS, boto3 picks them up from the task's IAM role (task role with polly:SynthesizeSpeech).
Locally, it uses your `aws configure` profile.
"""
import base64
import os
import socket

import boto3
from botocore.config import Config
from flask import Flask, jsonify, request
from flask_cors import CORS

app = Flask(__name__)
CORS(app)

REGION = os.environ.get("AWS_DEFAULT_REGION", "us-east-1")
VOICES = ["Joanna", "Matthew", "Amy", "Brian", "Emma", "Justin"]
MAX_TEXT = 3000

polly_client = boto3.client(
    "polly",
    region_name=REGION,
    config=Config(connect_timeout=5, read_timeout=20, retries={"max_attempts": 2}),
)


@app.get("/health")
def health():
    # "host" is the container's hostname, so you can see a new task after ECS replaces one.
    return jsonify({"status": "healthy", "service": "flask-polly-api", "host": socket.gethostname()}), 200


@app.get("/api/voices")
def get_voices():
    return jsonify({"voices": VOICES}), 200


@app.post("/api/generate")
def generate_speech():
    data = request.get_json(silent=True) or {}
    text = str(data.get("text", "Hello from Flask API on ECS"))
    voice_id = data.get("voiceId", "Joanna")

    if not text.strip():
        return jsonify({"error": "text is required"}), 400
    if len(text) > MAX_TEXT:
        return jsonify({"error": f"text too long (max {MAX_TEXT} characters)"}), 400
    if voice_id not in VOICES:
        return jsonify({"error": f"unsupported voice: {voice_id}"}), 400

    try:
        response = polly_client.synthesize_speech(
            Text=text, OutputFormat="mp3", VoiceId=voice_id, Engine="neural"
        )
        audio_base64 = base64.b64encode(response["AudioStream"].read()).decode("utf-8")
    except Exception as exc:
        app.logger.exception("Polly call failed")
        return jsonify({"error": f"Polly request failed: {exc.__class__.__name__}"}), 502

    return jsonify({"audioData": audio_base64, "message": "Audio generated successfully"}), 200


if __name__ == "__main__":
    # Local dev only. In the container, gunicorn runs the app (see Dockerfile).
    app.run(host="0.0.0.0", port=5000, debug=False)
