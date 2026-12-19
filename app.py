import os
import threading
import requests
from flask import Flask, request, jsonify

app = Flask(__name__)

GITHUB_TOKEN = os.environ.get("GITHUB_TOKEN", "")
TG_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "")
TG_CHAT = os.environ.get("TELEGRAM_CHAT_ID", "")

API_URL = "https://models.github.ai/inference/chat/completions"
MODEL = "openai/gpt-4.1-mini"
SYSTEM = (
    "Ты голосовой помощник на Яндекс Станции. "
    "Отвечай по-русски, коротко и понятно, 1-3 предложения, без списков и разметки."
)

histories = {}


def tg_send(text):
    if not TG_TOKEN or not TG_CHAT:
        return

    def run():
        try:
            requests.post(
                f"https://api.telegram.org/bot{TG_TOKEN}/sendMessage",
                json={"chat_id": TG_CHAT, "text": text},
                timeout=10,
            )
        except Exception:
            pass

    threading.Thread(target=run, daemon=True).start()


def ask_model(history):
    r = requests.post(
        API_URL,
        headers={
            "Authorization": f"Bearer {GITHUB_TOKEN}",
            "Content-Type": "application/json",
        },
        json={
            "model": MODEL,
            "messages": [{"role": "system", "content": SYSTEM}] + history,
            "max_tokens": 300,
        },
        timeout=2.8,
    )
    r.raise_for_status()
    return r.json()["choices"][0]["message"]["content"].strip()


def reply(text, end=False):
    return jsonify({"response": {"text": text, "end_session": end}, "version": "1.0"})


@app.route("/", methods=["GET", "POST"])
def alice():
    if request.method == "GET":
        return "ok"

    data = request.get_json(force=True, silent=True) or {}
    session = data.get("session", {})
    sid = session.get("session_id", "default")
    command = (data.get("request", {}).get("original_utterance") or "").strip()

    if session.get("new") or not command:
        histories[sid] = []
        return reply("Привет! Я твой помощник. О чём поговорим?")

    if command.lower() in ("выйти", "хватит", "стоп", "пока"):
        return reply("Пока! Буду ждать.", end=True)

    history = histories.setdefault(sid, [])
    history.append({"role": "user", "content": command})
    del history[:-10]

    try:
        answer = ask_model(history)
    except Exception:
        history.pop()
        answer = "Не успел ответить. Повтори, пожалуйста."

    if answer != "Не успел ответить. Повтори, пожалуйста.":
        history.append({"role": "assistant", "content": answer})

    tg_send(f"Вы: {command}\nПомощник: {answer}")
    return reply(answer)


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)))
