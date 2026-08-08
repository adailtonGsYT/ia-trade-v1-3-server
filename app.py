
import os, time, threading, random, math, sqlite3
from datetime import datetime
from flask import Flask, render_template, jsonify, request

app = Flask(__name__)
DB = os.path.join(os.path.dirname(__file__), "ia_trade.db")

STATE = {
    "running": False,
    "balance": 100.0,
    "start_balance": 100.0,
    "wins": 0,
    "losses": 0,
    "price": 2350.0,
    "tick": 0,
    "strategy": "IA Fusion",
    "asset": "XAUUSD Demo",
    "risk_pct": 1.0,
    "position": None,
    "prices": [],
    "last_signal": "WAIT",
    "confidence": 0.0,
    "peak": 100.0,
    "max_drawdown": 0.0,
    "started_at": None,
}

LOCK = threading.Lock()

def db():
    c = sqlite3.connect(DB, check_same_thread=False)
    c.row_factory = sqlite3.Row
    return c

def init_db():
    con = db()
    con.execute("""CREATE TABLE IF NOT EXISTS trades(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        ts TEXT,
        strategy TEXT,
        asset TEXT,
        side TEXT,
        entry REAL,
        exit REAL,
        result TEXT,
        pnl REAL,
        balance REAL,
        confidence REAL
    )""")
    con.commit()
    con.close()

def randn():
    return (random.random()+random.random()+random.random()-1.5)*0.9

def analyze(prices, price):
    if len(prices) < 20:
        return "WAIT", 35.0
    a = prices[-15:]
    avg = sum(a)/len(a)
    trend = prices[-1] - prices[max(0, len(prices)-8)]
    m = price - avg
    conf = min(94.0, abs(m)*24 + abs(trend)*8 + 48)
    if conf < 61:
        return "WAIT", conf
    return ("BUY" if (m + trend*0.3) > 0 else "SELL"), conf

def record_trade(side, entry, exitp, result, pnl, balance, conf):
    con = db()
    con.execute("""INSERT INTO trades(ts,strategy,asset,side,entry,exit,result,pnl,balance,confidence)
                   VALUES(?,?,?,?,?,?,?,?,?,?)""",
                (datetime.now().isoformat(timespec="seconds"),
                 STATE["strategy"], STATE["asset"], side, entry, exitp, result, pnl, balance, conf))
    con.commit()
    con.close()

def engine():
    while True:
        time.sleep(0.45)
        with LOCK:
            if not STATE["running"]:
                continue

            STATE["tick"] += 1
            STATE["price"] += math.sin(STATE["tick"]/20)*0.08 + randn()
            STATE["prices"].append(STATE["price"])
            if len(STATE["prices"]) > 500:
                STATE["prices"] = STATE["prices"][-500:]

            pos = STATE["position"]
            if pos:
                hit = None
                exitp = None
                if pos["side"] == "BUY":
                    if STATE["price"] <= pos["sl"]:
                        hit, exitp = "LOSS", pos["sl"]
                    elif STATE["price"] >= pos["tp"]:
                        hit, exitp = "WIN", pos["tp"]
                else:
                    if STATE["price"] >= pos["sl"]:
                        hit, exitp = "LOSS", pos["sl"]
                    elif STATE["price"] <= pos["tp"]:
                        hit, exitp = "WIN", pos["tp"]

                if hit:
                    pnl = pos["risk"]*2 if hit == "WIN" else -pos["risk"]
                    STATE["balance"] += pnl
                    if hit == "WIN": STATE["wins"] += 1
                    else: STATE["losses"] += 1
                    STATE["peak"] = max(STATE["peak"], STATE["balance"])
                    dd = (STATE["peak"] - STATE["balance"]) / STATE["peak"] if STATE["peak"] else 0
                    STATE["max_drawdown"] = max(STATE["max_drawdown"], dd)
                    record_trade(pos["side"], pos["entry"], exitp, hit, pnl, STATE["balance"], pos["confidence"])
                    STATE["position"] = None

            sig, conf = analyze(STATE["prices"], STATE["price"])
            STATE["last_signal"] = sig
            STATE["confidence"] = conf

            if STATE["position"] is None and sig != "WAIT" and random.random() < 0.25:
                risk = STATE["balance"] * (STATE["risk_pct"]/100)
                d = 1.25 + random.random()*0.75
                STATE["position"] = {
                    "side": sig,
                    "entry": STATE["price"],
                    "sl": STATE["price"]-d if sig=="BUY" else STATE["price"]+d,
                    "tp": STATE["price"]+2*d if sig=="BUY" else STATE["price"]-2*d,
                    "risk": risk,
                    "confidence": conf
                }

@app.route("/")
def index():
    return render_template("index.html")

@app.get("/api/status")
def status():
    with LOCK:
        total = STATE["wins"] + STATE["losses"]
        acc = (STATE["wins"]/total*100) if total else 0
        return jsonify({
            "running": STATE["running"],
            "balance": round(STATE["balance"],2),
            "start_balance": round(STATE["start_balance"],2),
            "profit": round(STATE["balance"]-STATE["start_balance"],2),
            "wins": STATE["wins"],
            "losses": STATE["losses"],
            "operations": total,
            "accuracy": round(acc,1),
            "price": round(STATE["price"],2),
            "signal": STATE["last_signal"],
            "confidence": round(STATE["confidence"],0),
            "position": STATE["position"],
            "strategy": STATE["strategy"],
            "asset": STATE["asset"],
            "max_drawdown": round(STATE["max_drawdown"]*100,2),
            "started_at": STATE["started_at"],
        })

@app.get("/api/trades")
def trades():
    con = db()
    rows = con.execute("SELECT * FROM trades ORDER BY id DESC LIMIT 100").fetchall()
    con.close()
    return jsonify([dict(r) for r in rows])

@app.post("/api/start")
def start():
    body = request.get_json(silent=True) or {}
    with LOCK:
        STATE["strategy"] = body.get("strategy", STATE["strategy"])
        STATE["asset"] = body.get("asset", STATE["asset"])
        STATE["risk_pct"] = float(body.get("risk_pct", STATE["risk_pct"]))
        if not STATE["started_at"]:
            STATE["started_at"] = datetime.now().isoformat(timespec="seconds")
        STATE["running"] = True
    return jsonify({"ok": True})

@app.post("/api/stop")
def stop():
    with LOCK:
        STATE["running"] = False
    return jsonify({"ok": True})

@app.post("/api/reset")
def reset():
    body = request.get_json(silent=True) or {}
    capital = float(body.get("capital", 100))
    with LOCK:
        STATE.update({
            "running": False, "balance": capital, "start_balance": capital,
            "wins":0, "losses":0, "price":2350.0, "tick":0,
            "position":None, "prices":[], "last_signal":"WAIT","confidence":0.0,
            "peak":capital, "max_drawdown":0.0, "started_at":None
        })
        for _ in range(40):
            STATE["price"] += randn()
            STATE["prices"].append(STATE["price"])
    con = db()
    con.execute("DELETE FROM trades")
    con.commit()
    con.close()
    return jsonify({"ok": True})

if __name__ == "__main__":
    init_db()
    if not STATE["prices"]:
        for _ in range(40):
            STATE["price"] += randn()
            STATE["prices"].append(STATE["price"])
    threading.Thread(target=engine, daemon=True).start()
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", "8000")))
