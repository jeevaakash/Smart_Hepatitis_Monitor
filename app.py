# app_streamlit_full.py
# Single-file Streamlit dashboard (Admin + Patient) with:
# - Login (admin/patient)
# - Multilingual UI
# - Model predictions (ensemble + iso)
# - Blockchain verify + tamper audit + email alerts
# - Voice output (gTTS)
# - Admin-only edit/insert
#
# Configure the DB / SMTP / model paths below

import streamlit as st
import pandas as pd
import numpy as np
import joblib
import mysql.connector
from mysql.connector import Error
import hashlib
import os
import json
from datetime import datetime
from gtts import gTTS
import tempfile
import time
import plotly.graph_objects as go
import plotly.express as px
import smtplib
from email.mime.text import MIMEText

st.set_page_config(layout="wide", page_title="Smart Hepatitis Monitor", page_icon="🩺")

# ---------------------------
# CONFIG (edit if needed)
# ---------------------------
DB_HOST = "localhost"
DB_PORT = 3306
DB_NAME = "hepatitis_monitor"

# Admin DB user (full access for writes, tamper snapshots, audit)
DB_ADMIN_USER = "admin_user"
DB_ADMIN_PASS = "Dhudhu_1706"   # <--- your admin pass

# Readonly DB user for patient view and public queries (grant SELECT only)
DB_READONLY_USER = "readonly_user"
DB_READONLY_PASS = "readonlypass"

# Models directory
MODELS_DIR = r"D:\smart_community_app\backend\models"

# SMTP (email) for alerts - use app password for Gmail
SMTP_USER = "ushagopalakrishnan078@gmail.com"
SMTP_PASS = "ljfm ylaz ycup vxsy"  # Use app password or real SMTP creds

# Admin email to notify
ADMIN_EMAILS = [SMTP_USER]

# Optional: Fast2SMS api key (if you want SMS alerts)
FAST2SMS_KEY = ""  # fill if you have

# ---------------------------
# Utility: DB connections
# ---------------------------
def get_conn(admin=False):
    cfg = {
        "host": DB_HOST,
        "port": DB_PORT,
        "database": DB_NAME
    }
    if admin:
        cfg.update({"user": DB_ADMIN_USER, "password": DB_ADMIN_PASS})
    else:
        cfg.update({"user": DB_READONLY_USER, "password": DB_READONLY_PASS})
    try:
        return mysql.connector.connect(**cfg)
    except Exception as e:
        st.error(f"DB connection error ({'admin' if admin else 'readonly'}): {e}")
        return None

# ---------------------------
# Load ML models (if present)
# ---------------------------
@st.cache_resource
def load_models():
    ensemble_path = os.path.join(MODELS_DIR, "ensemble_hepA.joblib")
    iso_path = os.path.join(MODELS_DIR, "iso_vitals.joblib")
    ensemble = None
    iso_pack = None
    try:
        if os.path.exists(ensemble_path):
            ensemble = joblib.load(ensemble_path)
        if os.path.exists(iso_path):
            iso_pack = joblib.load(iso_path)
    except Exception as e:
        st.warning(f"Model load warning: {e}")
    return ensemble, iso_pack

MODEL_PACK, ISO_PACK = load_models()

# ---------------------------
# Multilingual labels
# ---------------------------
LANGS = ["English","Hindi","Tamil","Telugu","Kannada","Malayalam"]
LABELS = {
    "English": {
        "title":"Smart Hepatitis Monitor",
        "login_admin":"Admin Login",
        "login_patient":"Patient Login",
        "username":"Username / Patient ID",
        "password":"Password",
        "login":"Login",
        "logout":"Logout",
        "patients":"Patients",
        "predict":"Predict",
        "blockchain":"Blockchain",
        "verify":"Verify Chain",
        "alerts":"Alerts",
        "add_patient":"Add Patient (Admin)",
        "edit_patient":"Edit Patient (Admin)",
        "search":"Search ID / Name",
        "run_pred":"Run Prediction",
        "anomaly":"Vitals Anomaly",
        "risk":"Hepatitis-A Risk",
        "download_csv":"Download CSV",
        "refresh":"Refresh"
    },
    "Hindi": { "title":"स्मार्ट हेपेटाइटिस मॉनिटर", "login_admin":"एडमिन लॉगिन", "login_patient":"रोगी लॉगिन",
               "username":"यूज़रनेम / रोगी ID", "password":"पासवर्ड", "login":"लॉगिन", "logout":"लॉगआउट",
               "patients":"रोगी", "predict":"पूर्वानुमान", "blockchain":"ब्लॉकचेन", "verify":"सत्यापित करें",
               "alerts":"अलर्ट", "add_patient":"रोगी जोड़ें (एडमिन)", "edit_patient":"रोगी संपादित (एडमिन)",
               "search":"ID / नाम खोजें", "run_pred":"पूर्वानुमान चलाएँ", "anomaly":"विसंगति", "risk":"हेपेटाइटिस-ए जोखिम",
               "download_csv":"CSV डाउनलोड", "refresh":"ताज़ा करें" },
    "Tamil": { "title":"ஸ்மார்ட் ஹெபடிடிஸ் மானிட்டர்", "login_admin":"அதிக pair", "login_patient":"நோயாளி உள்நுழைவு",
               "username":"பயனர்பெயர் / ID", "password":"கடவுச்சொல்", "login":"உள்நுழைய", "logout":"வெளியேறு",
               "patients":"நோயாளிகள்", "predict":"முன்னறிவு", "blockchain":"ப்ளாக்செயின்", "verify":"சரிபார்க்க",
               "alerts":"எச்சரிக்கைகள்", "add_patient":"நோயாளியைச் சேர்க்க (அட்மின்)","edit_patient":"திருத்து",
               "search":"ID / பெயர் தேடு", "run_pred":"அள்ளு", "anomaly":"தவறு", "risk":"ஆபத்து", "download_csv":"CSV இறக்குமதி", "refresh":"அப்டேட்" },
    "Telugu": { "title":"స్మార్ట్ హెపటైటిస్ మానిటర్", "login_admin":"అడ్మిన్ లాగిన్", "login_patient":"రోగి లాగిన్",
               "username":"పేరు / ID", "password":"పాస్వర్డ్", "login":"ప్రవేశించు", "logout":"లాగ్ఔట్",
               "patients":"రోగులు", "predict":"పరిభాష", "blockchain":"బ్లాక్‌చైన్", "verify":"సరిపోల్చు",
               "alerts":"అలర్ట్లు", "add_patient":"రోగిని జోడించండి (అడ్మిన్)","edit_patient":"సవరించు",
               "search":"ID లేదా పేరు శోధించు", "run_pred":"అంచనా", "anomaly":"విపరీతం", "risk":"అపాయం", "download_csv":"CSV డౌన్‌లోడ్", "refresh":"రీఫ్రెష్" },
    "Kannada": { "title":"ಸ್ಮಾರ್ಟ್ ಹೆಪಟೈಟಿಸ್ ಮಾನಿಟರ್", "login_admin":"ಆಡ್ಮಿನ್ ಲಾಗಿನ್", "login_patient":"ರೋಗಿ ಲಾಗಿನ್",
                 "username":"ಬಳಕೆದಾರ / ID", "password":"ಪಾಸ್‌ವರ್ಡ್", "login":"ಲಾಗಿನ್", "logout":"ಲಾಗ್ಔಟ್",
                 "patients":"ರോഗಿಗಳು", "predict":"ಅಂದಾಜು", "blockchain":"ಬ್ಲಾಕ್‌ಚೈನ್", "verify":"ಸತ್ಯಾಪನೆ",
                 "alerts":"ಅಲರ್ಟ್‌ಗಳು","add_patient":"ರೋಗಿಯನ್ನು ಸೇರಿಸಿ (ಅಡ್ಮಿನ್)","edit_patient":"ತಿದ್ದು",
                 "search":"ID / ಹೆಸರು ಹುಡುಕಿ", "run_pred":"ನುಡಿಸು", "anomaly":"ಅಸಾಮಾನ್ಯತೆ","risk":"ಅಪಾಯ","download_csv":"CSV ಡೌನ್ಲೋಡ್","refresh":"ರಿಫ್ರೆಶ್" },
    "Malayalam": { "title":"സ്മാർട്ട് ഹെപറ്റൈറ്റിസ് മോണിറ്റർ", "login_admin":"ആഡ്മിൻ ലോഗിൻ", "login_patient":"രോഗി ലോഗിൻ",
                   "username":"പേര് / ID", "password":"പാസ്സ്വർഡ്", "login":"ലോഗിൻ", "logout":"ലോഗൗട്ട്",
                   "patients":"രോഗികൾ", "predict":"ഭാവിഷ്യവാണി", "blockchain":"ബ്ലോക്ക്ചെയിൻ", "verify":"സത്യापിക്കുക",
                   "alerts":"അലേർട്ടുകൾ","add_patient":"രോഗി ചേർക്കുക (അഡ്മിൻ)","edit_patient":"എഡിറ്റ്",
                   "search":"ID അല്ലെങ്കിൽ പേര് തിരയുക","run_pred":"പ്രിഡിക്റ്റ്","anomaly":"യഥാർത്ഥവുമായ","risk":"അപായം","download_csv":"CSV ഡൗൺലോഡ്","refresh":"റിഫ്രെഷ്"}
}

# ---------------------------
# Helper: speak text using gTTS
# ---------------------------
def speak_text(text, lang_code="en"):
    try:
        tts = gTTS(text=text, lang=lang_code)
        fp = tempfile.NamedTemporaryFile(delete=False, suffix=".mp3")
        tts.save(fp.name)
        with open(fp.name, "rb") as f:
            audio_bytes = f.read()
        os.unlink(fp.name)
        return audio_bytes
    except Exception as e:
        st.warning(f"Voice error: {e}")
        return None

# ---------------------------
# Email alert helper
# ---------------------------
def send_email_alert(subject, body, to_addrs=ADMIN_EMAILS):
    try:
        msg = MIMEText(body)
        msg["Subject"] = subject
        msg["From"] = SMTP_USER
        msg["To"] = ", ".join(to_addrs)
        with smtplib.SMTP_SSL("smtp.gmail.com", 465) as server:
            server.login(SMTP_USER, SMTP_PASS)
            server.sendmail(SMTP_USER, to_addrs, msg.as_string())
        return True
    except Exception as e:
        st.warning(f"Email send failed: {e}")
        return False

# ---------------------------
# Blockchain verify function (runs read-only, but writes audit using admin conn when tamper found)
# ---------------------------
def verify_blockchain_and_record():
    conn = get_conn(admin=False)
    if conn is None:
        return {"status":"error","message":"DB read error"}
    cur = conn.cursor(dictionary=True)
    cur.execute("SELECT * FROM patient ORDER BY patient_id ASC")
    rows = cur.fetchall()
    conn.close()
    if not rows:
        return {"status":"empty"}
    # iterate and recalc
    for i, r in enumerate(rows):
        prev = "0" if i==0 else rows[i-1]['blockchain_hash']
        rec_str = f"{r['patient_id']}{r['name']}{r['age']}{r['gender']}{r['ip_address']}{prev}"
        calc = hashlib.sha256(rec_str.encode()).hexdigest()
        if calc != r['blockchain_hash']:
            # record tamper using admin
            aconn = get_conn(admin=True)
            if aconn:
                acur = aconn.cursor()
                now = datetime.now()
                # insert audit
                acur.execute("INSERT INTO tamper_audit (detected_at, tampered_record_id, patient_id, reason, created_by) VALUES (%s,%s,%s,%s,%s)",
                             (now, r['patient_id'], r['patient_id'], "hash_mismatch", "verifier"))
                aid = acur.lastrowid
                # snapshot
                acur.execute("""
                    INSERT INTO tamper_snapshot (audit_id, snapshot_time, record_id, patient_id, name, age, gender,
                        body_temperature, heart_rate, spo2, fever, fatigue, abdominal_pain, loss_of_appetite,
                        nausea, vomiting, dark_urine, jaundice, blockchain_hash, previous_hash, ip_address, extra_json)
                    VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                """, (aid, now, r['patient_id'], r['patient_id'], r['name'], r['age'], r['gender'],
                      r.get('body_temperature'), r.get('heart_rate'), r.get('spo2'),
                      r.get('fever'), r.get('fatigue'), r.get('abdominal_pain'), r.get('loss_of_appetite'),
                      r.get('nausea'), r.get('vomiting'), r.get('dark_urine'), r.get('jaundice'),
                      r.get('blockchain_hash'), r.get('previous_hash'), r.get('ip_address'),
                      json.dumps({"recalculated":calc})))
                # create security alert
                acur.execute("INSERT INTO security_alerts (user_name, attempted_time, action, patient_id, patient_name) VALUES (%s,%s,%s,%s,%s)",
                             ('verifier', now, f'block tamper detected patient_id={r["patient_id"]}', r['patient_id'], r['name']))
                aconn.commit()
                acur.close(); aconn.close()
            # notify via email
            subj = f"[Tamper ALERT] patient_id={r['patient_id']}"
            body = f"Tampering detected at patient_id={r['patient_id']} (name={r['name']}). Stored hash != recalculated.\nStored: {r['blockchain_hash']}\nExpected: {calc}\nTime: {datetime.now().isoformat()}"
            send_email_alert(subj, body)
            return {"status":"tampered","patient_id": r['patient_id'], "name": r['name']}
    return {"status":"valid"}

# ---------------------------
# Helper: fetch patient list (readonly)
# ---------------------------
@st.cache_data(ttl=30)
def load_patient_list(limit=2000):
    conn = get_conn(admin=False)
    if conn is None:
        return pd.DataFrame()
    df = pd.read_sql("SELECT patient_id, name, age, gender, body_temperature, heart_rate, spo2 FROM patient ORDER BY patient_id LIMIT %s", conn, params=(limit,))
    conn.close()
    return df

# ---------------------------
# AUTHENTICATION / SESSION
# ---------------------------
if "logged_in" not in st.session_state:
    st.session_state.logged_in = False
    st.session_state.role = None
    st.session_state.user = None

# Top bar: language + small style
col1, col2 = st.columns([8,2])
with col2:
    sel_lang = st.selectbox("Language", LANGS, index=0)
L = LABELS.get(sel_lang, LABELS["English"])

# Title + style
st.markdown(f"""
    <div style="background: linear-gradient(90deg,#4facfe,#00f2fe); padding:16px; border-radius:8px;">
      <h1 style="color:white; margin:0">{L['title']}</h1>
    </div>
""", unsafe_allow_html=True)

# If not logged in show login UI
if not st.session_state.logged_in:
    st.sidebar.header("Login")
    login_mode = st.sidebar.selectbox("Mode", ["Patient","Admin"])
    username = st.sidebar.text_input(L["username"])
    password = st.sidebar.text_input(L["password"], type="password")
    if st.sidebar.button(L["login"]):
        if login_mode == "Admin":
            # Admin login: check admin credentials (hard-coded DB_admin user check)
            if username == DB_ADMIN_USER and password == DB_ADMIN_PASS:
                st.session_state.logged_in = True
                st.session_state.role = "admin"
                st.session_state.user = username
                st.sidebar.success("Admin logged in")
            else:
                st.sidebar.error("Invalid admin credentials")
        else:
            # Patient login: require patient exists. Accept patient_id or name.
            conn = get_conn(admin=False)
            if conn:
                cur = conn.cursor()
                # if username looks like numeric id else search by name
                try:
                    # look up by patient_id or name
                    cur.execute("SELECT patient_id, name FROM patient WHERE patient_id = %s OR name = %s LIMIT 1", (username, username))
                    row = cur.fetchone()
                    if row:
                        st.session_state.logged_in = True
                        st.session_state.role = "patient"
                        st.session_state.user = {"patient_id": row[0], "name": row[1]}
                        st.sidebar.success("Patient logged in")
                    else:
                        st.sidebar.error("Patient not found. Use patient ID or exact name.")
                except Exception as e:
                    st.sidebar.error(f"DB error: {e}")
                finally:
                    cur.close(); conn.close()
    st.sidebar.write("Need admin? use admin_user / your admin pass")
    st.stop()

# Logged in: show logout button
st.sidebar.write(f"Logged in as: {st.session_state.user} ({st.session_state.role})")
if st.sidebar.button("Logout"):
    st.session_state.logged_in = False
    st.session_state.role = None
    st.session_state.user = None
    st.experimental_rerun()

# ---------------------------
# Main navigation
# ---------------------------
nav = st.sidebar.radio("", [L["patients"], L["predict"], L["blockchain"], L["alerts"]])

# ---------- PATIENTS PAGE ----------
if nav == L["patients"]:
    st.header(L["patients"])
    df_pat = load_patient_list(limit=2000)
    c1, c2 = st.columns([3,1])
    with c2:
        q = st.text_input(L["search"], "")
        if st.button(L["refresh"]):
            st.experimental_rerun()
    with c1:
        if q:
            ql = q.lower()
            df_show = df_pat[df_pat.apply(lambda r: ql in str(r['patient_id']).lower() or ql in str(r['name']).lower(), axis=1)]
        else:
            df_show = df_pat
        st.dataframe(df_show.head(1000), use_container_width=True)

    # If patient logged in show their single summary
    if st.session_state.role == "patient":
        pid = st.session_state.user.get("patient_id")
        conn = get_conn(admin=False)
        if conn:
            rec = pd.read_sql("SELECT * FROM patient WHERE patient_id = %s", conn, params=(pid,))
            conn.close()
            if not rec.empty:
                rec = rec.iloc[0].to_dict()
                st.subheader(f"Patient: {rec.get('name')}  (ID {rec.get('patient_id')})")
                col1, col2, col3 = st.columns(3)
                col1.metric("Temperature (°C)", rec.get('body_temperature'))
                col2.metric("Heart rate (bpm)", rec.get('heart_rate'))
                col3.metric("SpO2 (%)", rec.get('spo2'))
                st.markdown("*Symptoms*")
                sx = {k: rec.get(k) for k in ['fever','fatigue','abdominal_pain','loss_of_appetite','nausea','vomiting','dark_urine','jaundice']}
                st.json(sx)
            else:
                st.error("Patient record not found.")
    # Admin features: add / edit
    if st.session_state.role == "admin":
        st.markdown("---")
        st.subheader(L["add_patient"])
        with st.form("add_patient_form"):
            name = st.text_input("Name")
            age = st.number_input("Age", 0, 120, 30)
            gender = st.selectbox("Gender", ["Male","Female"])
            body_temperature = st.number_input("Body Temperature °C", 30.0, 45.0, 37.0, 0.1)
            heart_rate = st.number_input("Heart rate", 30, 200, 80)
            spo2 = st.number_input("SpO2", 50, 100, 96)
            fever = st.selectbox("Fever", [0,1])
            fatigue = st.selectbox("Fatigue", [0,1])
            abdominal_pain = st.selectbox("Abdominal Pain", [0,1])
            loss_of_appetite = st.selectbox("Loss of Appetite", [0,1])
            nausea = st.selectbox("Nausea", [0,1])
            vomiting = st.selectbox("Vomiting", [0,1])
            dark_urine = st.selectbox("Dark Urine", [0,1])
            jaundice = st.selectbox("Jaundice", [0,1])
            hepatitis_a_status = st.selectbox("Hepatitis A (0/1)", [0,1])
            submitted = st.form_submit_button("Add patient")
            if submitted:
                prev = "0"
                # find last hash
                conn = get_conn(admin=True)
                if conn:
                    cur = conn.cursor(dictionary=True)
                    cur.execute("SELECT blockchain_hash FROM patient ORDER BY patient_id DESC LIMIT 1")
                    last = cur.fetchone()
                    prev = last['blockchain_hash'] if last else "0"
                    rec_str = f"{name}{age}{gender}{prev}"
                    h = hashlib.sha256(rec_str.encode()).hexdigest()
                    try:
                        insert_sql = """INSERT INTO patient (name, age, gender, body_temperature, heart_rate, spo2, fever, fatigue, abdominal_pain,
                                        loss_of_appetite, nausea, vomiting, dark_urine, jaundice, hepatitis_a_status,
                                        risk_score, ip_address, blockchain_hash, previous_hash)
                                        VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)"""
                        risk_score = float(fever+fatigue+jaundice+dark_urine) / 4.0
                        ip = "0.0.0.0"
                        vals = (name, age, gender, body_temperature, heart_rate, spo2, fever, fatigue, abdominal_pain,
                                loss_of_appetite, nausea, vomiting, dark_urine, jaundice, hepatitis_a_status,
                                risk_score, ip, h, prev)
                        cur.execute(insert_sql, vals)
                        conn.commit()
                        st.success("Patient added")
                    except Exception as e:
                        st.error(f"Insert error: {e}")
                    finally:
                        cur.close(); conn.close()

# ---------- PREDICT PAGE ----------
elif nav == L["predict"]:
    st.header(L["predict"])
    st.write("Live prediction & anomaly detection")

    # allow choosing existing patient or manual input
    df_pat = load_patient_list(limit=2000)
    choose = st.selectbox("Pick patient (or choose Manual)", ["-- Manual --"] + (df_pat['patient_id'].tolist() if not df_pat.empty else []))
    inputs = {}
    if choose != "-- Manual --":
        conn = get_conn(admin=False)
        rec = pd.read_sql("SELECT * FROM patient WHERE patient_id = %s", conn, params=(choose,))
        conn.close()
        if not rec.empty:
            rec = rec.iloc[0].to_dict()
            inputs = rec
        else:
            st.error("Patient not found")
    else:
        # manual inputs
        inputs = {
            "age": st.number_input("Age", 0, 120, 30),
            "gender": st.selectbox("Gender", ["Male","Female"]),
            "body_temperature": st.number_input("Body Temperature °C", 34.0, 43.0, 37.0, 0.1),
            "heart_rate": st.number_input("Heart Rate", 30, 200, 80),
            "spo2": st.number_input("SpO2 (%)", 60, 100, 96),
            "fever": st.selectbox("Fever", [0,1]),
            "fatigue": st.selectbox("Fatigue", [0,1]),
            "abdominal_pain": st.selectbox("Abdominal Pain", [0,1]),
            "loss_of_appetite": st.selectbox("Loss of Appetite", [0,1]),
            "nausea": st.selectbox("Nausea", [0,1]),
            "vomiting": st.selectbox("Vomiting", [0,1]),
            "dark_urine": st.selectbox("Dark Urine", [0,1]),
            "jaundice": st.selectbox("Jaundice", [0,1])
        }

    if st.button(L["run_pred"]):
        if MODEL_PACK is None:
            st.warning("Model not found. Train models and place them in models/ directory.")
        else:
            # Build DF matching training features
            # model might be saved as dict with 'model' inside or directly a pipeline
            model = MODEL_PACK.get("model") if isinstance(MODEL_PACK, dict) and "model" in MODEL_PACK else MODEL_PACK
            # pick columns used earlier in training
            X = pd.DataFrame([{
                "age": inputs.get("age"),
                "gender": inputs.get("gender"),
                "body_temperature": inputs.get("body_temperature"),
                "heart_rate": inputs.get("heart_rate"),
                "spo2": inputs.get("spo2"),
                "fever": inputs.get("fever",0),
                "fatigue": inputs.get("fatigue",0),
                "abdominal_pain": inputs.get("abdominal_pain",0),
                "loss_of_appetite": inputs.get("loss_of_appetite",0),
                "nausea": inputs.get("nausea",0),
                "vomiting": inputs.get("vomiting",0),
                "dark_urine": inputs.get("dark_urine",0),
                "jaundice": inputs.get("jaundice",0)
            }])
            try:
                pred = model.predict(X)[0]
                prob = model.predict_proba(X)[0][1]*100 if hasattr(model, "predict_proba") else None
            except Exception as e:
                st.error(f"Prediction error: {e}")
                pred = None; prob = None

            # Anomaly
            anomaly = None
            if ISO_PACK:
                try:
                    iso = ISO_PACK.get("iso") if isinstance(ISO_PACK, dict) and "iso" in ISO_PACK else ISO_PACK
                    vcols = ISO_PACK.get("vital_cols", ["body_temperature","heart_rate","spo2"]) if isinstance(ISO_PACK, dict) else ["body_temperature","heart_rate","spo2"]
                    an = iso.predict(X[vcols])[0]
                    anomaly = (an == -1)
                except Exception as e:
                    st.warning(f"Anomaly check error: {e}")
                    anomaly = None

            # show results
            if anomaly:
                st.warning("⚠ Vitals anomaly detected — manual review recommended")
            else:
                st.success("Vitals normal" if anomaly is False else "Vitals check unknown")

            if pred == 1:
                st.error(f"🚨 {L['risk']}: HIGH (prob {prob:.1f}%)" if prob else f"🚨 {L['risk']}: HIGH")
            else:
                st.success(f"✅ {L['risk']}: LOW (prob {prob:.1f}%)" if prob else f"✅ {L['risk']}: LOW")

            # voice speak
            voice = speak_text(f"Prediction: {'High risk of Hepatitis A' if pred==1 else 'Low risk of Hepatitis A'}. Probability {prob:.1f} percent." if prob else f"Prediction: {'High' if pred==1 else 'Low'} risk.")
            if voice:
                st.audio(voice, format="audio/mp3")

            # store prediction if admin chooses
            if st.session_state.role == "admin" and st.checkbox("Store prediction in DB"):
                conn = get_conn(admin=True)
                if conn:
                    cur = conn.cursor()
                    try:
                        cur.execute("""INSERT INTO patient_predictions (patient_id, anomaly_detected, hepatitis_prediction, risk_probability)
                                       VALUES (%s,%s,%s,%s)""", (inputs.get("patient_id"), int(bool(anomaly)), int(pred if pred is not None else 0), float(prob if prob else 0.0)))
                        conn.commit()
                        st.success("Prediction stored")
                    except Exception as e:
                        st.error(f"Store error: {e}")
                    finally:
                        cur.close(); conn.close()

# ---------- BLOCKCHAIN PAGE ----------
elif nav == L["blockchain"]:
    st.header(L["blockchain"])
    st.write("Verify chained hashes to detect tampering.")
    if st.button(L["verify"]):
        res = verify_blockchain_and_record()
        if res.get("status") == "valid":
            st.success("✅ Blockchain verified — all records authentic.")
            audio = speak_text("Blockchain verified. All records are authentic.")
            if audio:
                st.audio(audio, format="audio/mp3")
        elif res.get("status") == "tampered":
            pid = res.get("patient_id")
            name = res.get("name")
            st.error(f"Tampering detected at patient_id={pid} (name={name})")
            audio = speak_text(f"Tampering detected for patient id {pid}", lang_code="en")
            if audio:
                st.audio(audio, format="audio/mp3")
        else:
            st.warning("No records or an error occurred.")

    st.markdown("---")
    st.subheader("Recent security alerts")
    conn = get_conn(admin=False)
    if conn:
        try:
            alerts = pd.read_sql("SELECT * FROM security_alerts ORDER BY attempted_time DESC LIMIT 50", conn)
            st.dataframe(alerts, use_container_width=True)
        except Exception as e:
            st.warning(f"Could not load alerts: {e}")
        finally:
            conn.close()

# ---------- ALERTS PAGE ----------
elif nav == L["alerts"]:
    st.header(L["alerts"])
    st.write("Security alerts & resend notifications (admin)")
    conn = get_conn(admin=False)
    if conn:
        try:
            df_alerts = pd.read_sql("SELECT * FROM security_alerts ORDER BY attempted_time DESC LIMIT 200", conn)
            st.dataframe(df_alerts, use_container_width=True)
        except Exception as e:
            st.error(f"Alert load error: {e}")
        finally:
            conn.close()

    if st.session_state.role == "admin":
        if st.button("Resend unsent alerts (email)"):
            conn2 = get_conn(admin=True)
            if conn2:
                cur = conn2.cursor(dictionary=True)
                cur.execute("SELECT * FROM security_alerts WHERE notified=0 ORDER BY attempted_time ASC LIMIT 50")
                rows = cur.fetchall()
                for r in rows:
                    body = f"SECURITY ALERT\nUser: {r['user_name']}\nTime: {r['attempted_time']}\nAction: {r['action']}\nPatient ID: {r.get('patient_id')}\nPatient Name: {r.get('patient_name')}"
                    send_email_alert("[Tamper Alert] " + str(r.get('action')), body)
                    # mark notified
                    cur2 = conn2.cursor()
                    cur2.execute("UPDATE security_alerts SET notified=1 WHERE alert_id=%s", (r['alert_id'],))
                    conn2.commit()
                    cur2.close()
                st.success("Resent and marked")

# Footer
st.markdown("---")
st.caption("Demo: blockchain + tamper audit + ML predictions. Secure secrets before production.")