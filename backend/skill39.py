"""
Skill 39 - Auto Improving - persistent performance-based learning (Rules 1-8)
"""
from datetime import datetime, timezone
from sqlalchemy import text

def get_engine():
    from app import engine
    return engine

def record_prediction_result(skill_ids: list[int], symbol: str, formation_hash: str, interval: str, outcome: str):
    """Called after settlement - Rule 7: ignore cancelled/invalid already filtered upstream"""
    if outcome not in ("WIN","LOSS","FLAT"):
        return
    with get_engine().begin() as db:
        for sid in skill_ids:
            # Upsert performance
            db.execute(text("""
                INSERT INTO skill_performance (skill_id, symbol, formation_hash, interval, wins, losses, flats, weight, fails)
                VALUES (:sid, :sym, :fh, :int, :w, :l, :f, 1.0, 0)
                ON CONFLICT (skill_id, symbol, formation_hash) DO UPDATE SET
                    wins = skill_performance.wins + :w,
                    losses = skill_performance.losses + :l,
                    flats = skill_performance.flats + :f,
                    fails = CASE WHEN :outcome='LOSS' THEN skill_performance.fails+1 ELSE 0 END,
                    last_update = NOW()
            """), {"sid":sid,"sym":symbol,"fh":formation_hash,"int":interval,"w":1 if outcome=="WIN" else 0,"l":1 if outcome=="LOSS" else 0,"f":1 if outcome=="FLAT" else 0,"outcome":outcome})

            # Check rules after update
            row = db.execute(text("SELECT fails, weight FROM skill_performance WHERE skill_id=:sid AND symbol=:sym AND formation_hash=:fh"),
                             {"sid":sid,"sym":symbol,"fh":formation_hash}).mappings().first()
            if not row:
                continue
            fails = row["fails"]; weight = row["weight"]

            # Rule 1: 2+ fails -> 0.92 weight
            if fails >= 2 and weight == 1.0:
                db.execute(text("UPDATE skill_performance SET weight=0.92 WHERE skill_id=:sid AND symbol=:sym AND formation_hash=:fh"),
                           {"sid":sid,"sym":symbol,"fh":formation_hash})
                db.execute(text("""
                    INSERT INTO skill_learning_log (skill_id, symbol, formation_hash, adjustment, reason)
                    VALUES (:sid, :sym, :fh, :adj, :reason)
                """), {"sid":sid,"sym":symbol,"fh":formation_hash,"adj":"weight 1.0 -> 0.92","reason":f"Rule1: 2 fails on formation {formation_hash}"})

            # Rule 2: 3 fails -> min 72% requirement (stored as fails flag, engine checks)
            if fails >= 3:
                db.execute(text("""
                    INSERT INTO skill_learning_log (skill_id, symbol, formation_hash, adjustment, reason)
                    VALUES (:sid, :sym, :fh, 'min_conf 72%', :reason)
                """), {"sid":sid,"sym":symbol,"fh":formation_hash,"reason":f"Rule2: 3 fails on {formation_hash}, min 72%"})

def get_skill_weight(skill_id: int, symbol: str, formation_hash: str) -> float:
    with get_engine().connect() as db:
        row = db.execute(text("SELECT weight, fails FROM skill_performance WHERE skill_id=:sid AND symbol=:sym AND formation_hash=:fh"),
                         {"sid":skill_id,"sym":symbol,"fh":formation_hash}).mappings().first()
        if not row:
            return 1.0
        # Rule 5: don't double-penalize same failure - weight already 0.92, don't reapply
        return float(row["weight"])

def get_min_conf_for_formation(formation_hash: str, symbol: str) -> int:
    with get_engine().connect() as db:
        row = db.execute(text("SELECT MAX(fails) as mf FROM skill_performance WHERE formation_hash=:fh AND symbol=:sym"),
                         {"fh":formation_hash,"sym":symbol}).mappings().first()
        if row and row["mf"] and row["mf"] >=3:
            return 72
        return 60  # default Auto

