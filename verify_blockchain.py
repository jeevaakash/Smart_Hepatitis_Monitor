# verifier.py
import hashlib, json
from db_helper import get_conn_admin, get_conn_readonly
from datetime import datetime

# Simple wrapper to centralize DB connections (create db_helper.py below)
# But to keep minimal, we'll add helper functions inside this file for now.

import os
from dotenv import load_dotenv
import mysql.connector
load_dotenv()

DB_ADMIN = dict(host=os.getenv("DB_HOST","localhost"), port=int(os.getenv("DB_PORT",3306)),
                user=os.getenv("DB_ADMIN_USER","admin_user"), password=os.getenv("DB_ADMIN_PASS","Dhudhu_1706"),
                database=os.getenv("DB_NAME","hepatitis_monitor"))
DB_READ = dict(host=os.getenv("DB_HOST","localhost"), port=int(os.getenv("DB_PORT",3306)),
                user=os.getenv("DB_READONLY_USER","readonly_user"), password=os.getenv("DB_READONLY_PASS","readonlypass"),
                database=os.getenv("DB_NAME","hepatitis_monitor"))

def get_admin_conn(): return mysql.connector.connect(**DB_ADMIN)
def get_read_conn(): return mysql.connector.connect(**DB_READ)

def compute_hash(rec, prev_hash):
    s = f"{rec['pid']}{rec['name']}{rec['age']}{rec['gender']}{rec['ip_address']}{prev_hash}"
    return hashlib.sha256(s.encode()).hexdigest()

def run_once():
    conn = get_read_conn()
    cur = conn.cursor(dictionary=True)
    cur.execute("SELECT * FROM patient ORDER BY patient_id ASC")
    rows = cur.fetchall()
    cur.close(); conn.close()
    for i, r in enumerate(rows):
        prev = "0" if i==0 else rows[i-1]['blockchain_hash']
        calc = compute_hash(r, prev)
        if calc != r['blockchain_hash']:
            # record audit using admin conn
            aconn = get_admin_conn()
            acur = aconn.cursor()
            now = datetime.now()
            acur.execute("INSERT INTO tamper_audit (detected_at, tampered_record_id, patient_pid, reason, created_by) VALUES (%s,%s,%s,%s,%s)",
                         (now, r['patient_id'], r['pid'], 'hash_mismatch', 'verifier'))
            aid = acur.lastrowid
            acur.execute("""INSERT INTO tamper_snapshot (audit_id, snapshot_time, record_id, patient_pid, name, age, gender, body_temperature, heart_rate,
                           spo2, fever, fatigue, abdominal_pain, loss_of_appetite, nausea, vomiting, dark_urine, jaundice, blockchain_hash, previous_hash, ip_address, extra_json)
                           VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
                         (aid, now, r['patient_id'], r['pid'], r['name'], r['age'], r['gender'], r.get('body_temperature'),
                          r.get('heart_rate'), r.get('spo2'), r.get('fever'), r.get('fatigue'), r.get('abdominal_pain'),
                          r.get('loss_of_appetite'), r.get('nausea'), r.get('vomiting'), r.get('dark_urine'),
                          r.get('jaundice'), r.get('blockchain_hash'), r.get('previous_hash'), r.get('ip_address'),
                          json.dumps({"recalculated": calc})))
            aconn.commit()
            # security alert
            acur.execute("INSERT INTO security_alerts (user_name, attempted_time, action, patient_pid, patient_name) VALUES (%s,%s,%s,%s,%s)",
                         ('verifier', now, f'block tamper detected pid={r["pid"]}', r['pid'], r['name']))
            aconn.commit()
            acur.close(); aconn.close()
            return {"status":"tampered","pid": r['pid']}
    return {"status":"valid"}

if __name__ == "__main__":
    print(run_once())