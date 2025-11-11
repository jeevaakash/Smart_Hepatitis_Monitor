# app_streamlit_final_v4.py
# Smart Hepatitis Monitor – Final single-file app
# Run: streamlit run app_streamlit_final_v4.py

import os, time, json, hashlib, smtplib, requests, threading
from datetime import datetime
from io import BytesIO

import streamlit as st
import pandas as pd
import numpy as np
import mysql.connector
from mysql.connector import Error
from email.mime.text import MIMEText
from gtts import gTTS
import joblib
import plotly.graph_objects as go

# -------------------------------
# CONFIG: DB + SMTP + Models
# -------------------------------
DB = dict(
    host="localhost", port=3306, database="hepatitis_monitor",
    admin_user="admin_user", admin_pass="Dhudhu_1706",
    ro_user="readonly_user", ro_pass="readonlypass"
)

SMTP = dict(
    host="smtp.gmail.com", port=465,
    user="ushagopalakrishnan078@gmail.com",
    pwd="ljfm ylaz ycup vxsy",            # <-- Your Gmail App Password
    to="vsudheerkumar616@gmail.com"       # Alerts go to this mail
)

MODEL_PATH = "models/ensemble_hepA.joblib"
ISO_PATH   = "models/iso_vitals.joblib"

# -------------------------------
# Utilities
# -------------------------------
def get_conn(admin=False):
    user = DB["admin_user"] if admin else DB["ro_user"]
    pwd  = DB["admin_pass"] if admin else DB["ro_pass"]
    try:
        return mysql.connector.connect(
            host=DB["host"], port=DB["port"], database=DB["database"],
            user=user, password=pwd, autocommit=False
        )
    except Error as e:
        st.error(f"Database connection failed: {e}")
        return None

def send_mail(subject, body):
    try:
        msg = MIMEText(body)
        msg["Subject"] = subject
        msg["From"] = SMTP["user"]
        msg["To"] = SMTP["to"]
        with smtplib.SMTP_SSL(SMTP["host"], SMTP["port"]) as s:
            s.login(SMTP["user"], SMTP["pwd"])
            s.sendmail(SMTP["user"], [SMTP["to"]], msg.as_string())
        return True
    except Exception as e:
        st.warning(f"Email send error: {e}")
        return False

def get_public_ip():
    try:
        return requests.get("https://api.ipify.org", timeout=5).text
    except:
        return "Unknown"

def speak(text, lang_code):
    """Multilingual voice (en, ta, hi, te, kn, ml)."""
    try:
        t = gTTS(text=text, lang=lang_code)
        buf = BytesIO()
        t.write_to_fp(buf)
        buf.seek(0)
        st.audio(buf.read(), format="audio/mp3")
    except Exception as e:
        print("TTS Error:", e)

# -------------------------------
# Multilingual labels + TTS lang map
# -------------------------------
LANGS = ["English","Tamil","Hindi","Telugu","Kannada","Malayalam"]
TTS_LANG = {
    "English":"en", "Tamil":"ta", "Hindi":"hi",
    "Telugu":"te", "Kannada":"kn", "Malayalam":"ml"
}
L = {
 "English":{"title":"Smart Hepatitis Monitor","login":"Login","username":"Username","password":"Password","signin":"Sign In","logout":"Logout",
            "patients":"Patients","predict":"Prediction","verify":"Blockchain Verify","alerts":"Alerts","admin":"Admin Panel",
            "welcome":"Welcome","ip":"Your IP","edit_note":"Request a correction (sent to admin)","send_req":"Send Request",
            "all_patients":"All Patients","search":"Search by ID or name","insert":"Insert New","update":"Update","delete":"Delete",
            "run_pred":"Run Prediction","age":"Age","gender":"Gender","temp":"Body Temp (°C)","hr":"Heart Rate","spo2":"SpO2","fever":"Fever","fatigue":"Fatigue","jaundice":"Jaundice",
            "verify_btn":"Run Chain Verification","tamper":"Tampering detected","ok":"All records valid","alerts_recent":"Recent Alerts",
            "edit_one_col":"You can propose a change to exactly one field below:"},
 "Tamil":{"title":"ஸ்மார்ட் ஹெபடிடிஸ் மானிட்டர்","login":"உள்நுழைவு","username":"பயனர் பெயர்","password":"கடவுச்சொல்","signin":"உள்நுழை","logout":"வெளியேறு",
           "patients":"நோயாளிகள்","predict":"முன்னறிவு","verify":"ப்ளாக்செயின் சரிபார்ப்பு","alerts":"எச்சரிக்கைகள்","admin":"நிர்வாகம்",
           "welcome":"வரவேற்பு","ip":"உங்கள் IP","edit_note":"திருத்த கோரிக்கை (அட்மினுக்கு செல்லும்)","send_req":"அனுப்பு",
           "all_patients":"அனைத்து நோயாளிகள்","search":"ID/பெயர் மூலம் தேடவும்","insert":"புதியது சேர்க்க","update":"புதுப்பிக்க","delete":"அழிக்க",
           "run_pred":"முன்னறிவு இயக்கு","age":"வயது","gender":"பாலினம்","temp":"உடல் வெப்பநிலை (°C)","hr":"இதய துடிப்பு","spo2":"SpO2","fever":"காய்ச்சல்","fatigue":"சோர்வு","jaundice":"காமாலை",
           "verify_btn":"சரிபார்க்க","tamper":"தொந்தரவு கண்டறியப்பட்டது","ok":"அனைத்து பதிவுகள் சரியானவை","alerts_recent":"சமீப எச்சரிக்கைகள்",
           "edit_one_col":"கீழே ஒரு புலத்திற்கே மாற்றம் கோரலாம்:"},
 "Hindi":{"title":"स्मार्ट हेपेटाइटिस मॉनिटर","login":"लॉगिन","username":"उपयोगकर्ता नाम","password":"पासवर्ड","signin":"लॉगिन","logout":"लॉगआउट",
           "patients":"रोगी","predict":"पूर्वानुमान","verify":"ब्लॉकचेन सत्यापन","alerts":"अलर्ट","admin":"प्रशासन",
           "welcome":"स्वागत है","ip":"आपका IP","edit_note":"संपादन अनुरोध (एडमिन को जाएगा)","send_req":"भेजें",
           "all_patients":"सभी रोगी","search":"आईडी/नाम से खोज","insert":"नया जोड़ें","update":"अद्यतन","delete":"हटाएँ",
           "run_pred":"पूर्वानुमान चलाएँ","age":"आयु","gender":"लिंग","temp":"शरीर ताप (°C)","hr":"हृदय दर","spo2":"SpO2","fever":"बुखार","fatigue":"थकान","jaundice":"पीलिया",
           "verify_btn":"सत्यापन चलाएँ","tamper":"छेड़छाड़ मिली","ok":"सभी रिकॉर्ड वैध","alerts_recent":"हाल के अलर्ट",
           "edit_one_col":"नीचे केवल एक फ़ील्ड बदलने का अनुरोध करें:"},
 "Telugu":{"title":"స్మార్ట్ హెపటైటిస్ మానిటర్","login":"లాగిన్","username":"వాడుకరి పేరు","password":"పాస్వర్డ్","signin":"ప్రవేశించు","logout":"లాగ్ అవుట్",
            "patients":"రోగులు","predict":"అంచనా","verify":"బ్లాక్‌చైన్ ధృవీకరణ","alerts":"అలర్ట్లు","admin":"అడ్మిన్ ప్యానల్",
            "welcome":"స్వాగతం","ip":"మీ IP","edit_note":"సవరణ అభ్యర్థన (అడ్మిన్‌కు)","send_req":"పంపండి",
            "all_patients":"అన్ని రోగులు","search":"ID/పేరు ద్వారా శోధన","insert":"కొత్తది జోడించు","update":"నవీకరణ","delete":"తొలగించు",
            "run_pred":"అంచనా నడపండి","age":"వయసు","gender":"లింగం","temp":"శరీర ఉష్ణం (°C)","hr":"హృదయ వేగం","spo2":"SpO2","fever":"జ్వరం","fatigue":"అలసట","jaundice":"కామెర్ల",
            "verify_btn":"ధృవీకరించు","tamper":"చెదరింపు గుర్తించబడింది","ok":"అన్ని రికార్డ్లు సరైనవి","alerts_recent":"ఇటీవలి అలర్ట్లు",
            "edit_one_col":"ఇక కింద ఒక్క ఫీల్డ్‌కు మాత్రమే మార్పు అడగండి:"},
 "Kannada":{"title":"ಸ್ಮಾರ್ಟ್ ಹೆಪಟೈಟಿಸ್ ಮಾನಿಟರ್","login":"ಲಾಗಿನ್","username":"ಬಳಕೆದಾರ ಹೆಸರು","password":"ಪಾಸ್ವರ್ಡ್","signin":"ಲಾಗಿನ್","logout":"ಲಾಗ್ ಔಟ್",
            "patients":"ರೋಗಿಗಳು","predict":"ಭವಿಷ್ಯವಾಣಿ","verify":"ಬ್ಲಾಕ್‌ಚೈನ್ ಪರಿಶೀಲನೆ","alerts":"ಎಚ್ಚರಿಕೆಗಳು","admin":"ನಿರ್ವಹಣೆ",
            "welcome":"ಸ್ವಾಗತ","ip":"ನಿಮ್ಮ IP","edit_note":"ತಿದ್ದುಪಡಿ ವಿನಂತಿ (ಅಡ್ಮಿನ್ ಗೆ)","send_req":"ಕಳುಹಿಸಿ",
            "all_patients":"ಎಲ್ಲಾ ರೋಗಿಗಳು","search":"ಐಡಿ/ಹೆಸರು ಹುಡುಕಿ","insert":"ಹೊಸದು ಸೇರಿಸಿ","update":"ನವೀಕರಿಸಿ","delete":"ಅಳಿಸಿ",
            "run_pred":"ಭವಿಷ್ಯವಾಣಿ ಚಾಲನೆ","age":"ವಯಸ್ಸು","gender":"ಲಿಂಗ","temp":"ದೇಹ ಉಷ್ಣ (°C)","hr":"ಹೃದಯ ದರ","spo2":"SpO2","fever":"ಜ್ವರ","fatigue":"ದಣಿವು","jaundice":"ಕಾಮಳ",
            "verify_btn":"ಪರಿಶೀಲಿಸಿ","tamper":"ಚೆಡವು ಪತ್ತೆ","ok":"ಎಲ್ಲಾ ದಾಖಲೆಗಳು ಸರಿಯಿದೆ","alerts_recent":"ಇತ್ತೀಚಿನ ಎಚ್ಚರಿಕೆಗಳು",
            "edit_one_col":"ಕೆಳಗೊಂದು ಕ್ಷೇತ್ರಕ್ಕೆ ಮಾತ್ರ ಬದಲಾವಣೆ ಕೇಳಿ:"},
 "Malayalam":{"title":"സ്മാർട്ട് ഹെപറ്റൈറ്റിസ് മോണിറ്റർ","login":"ലോഗിൻ","username":"ഉപയോക്തൃനാമം","password":"പാസ്‌വേഡ്","signin":"പ്രവേശിക്കുക","logout":"പുറത്തുകടക്കുക",
              "patients":"രോഗികൾ","predict":"പ്രവചനം","verify":"ബ്ലോക്ക്‌ചെയിൻ പരിശോധന","alerts":"അലർട്ടുകൾ","admin":"അഡ്മിൻ പാനൽ",
              "welcome":"സ്വാഗതം","ip":"നിങ്ങളുടെ IP","edit_note":"തിരുത്തൽ അഭ്യർത്ഥന (അഡ്മിന്)","send_req":"അയക്കുക",
              "all_patients":"എല്ലാ രോഗികളും","search":"ഐഡി/പേര് ഉപയോഗിച്ച് തിരയുക","insert":"പുതിയത് ചേർക്കുക","update":"അപ്ഡേറ്റ്","delete":"നീക്കംചെയ്യുക",
              "run_pred":"പ്രവചനം നടത്തുക","age":"പ്രായം","gender":"ലിംഗം","temp":"ശരീര താപം (°C)","hr":"ഹൃദയമിടിപ്പ്","spo2":"SpO2","fever":"ജ്വരം","fatigue":"ക്ഷീണം","jaundice":"കാമാളം",
              "verify_btn":"പരിശോധിക്കുക","tamper":"ചെഡൽ കണ്ടെത്തി","ok":"എല്ലാ രേഖകളും ശരിയാണ്","alerts_recent":"സമീപകാല അലർട്ടുകൾ",
              "edit_one_col":"താഴെ ഒരു ഫീൽഡ് മാത്രമേ മാറ്റം അഭ്യർത്ഥിക്കൂ:"}
}

# -------------------------------
# Theme
# -------------------------------
st.set_page_config(page_title="Smart Hepatitis Monitor", layout="wide")
st.markdown("""
<style>
@keyframes gradientMove {
  0%{background-position:0% 50%} 50%{background-position:100% 50%} 100%{background-position:0% 50%}
}
[data-testid="stAppViewContainer"]{
  background: linear-gradient(-45deg,#0b1020,#10163d,#0d1c46,#1b2a7a);
  background-size:400% 400%; animation:gradientMove 22s ease infinite; color:#eaeaea;
}
.glass{ backdrop-filter: blur(10px); background: rgba(255,255,255,0.05); border: 1px solid rgba(255,255,255,0.12); border-radius:16px; padding:14px; }
.stButton>button{border:none;border-radius:10px;padding:0.5rem 1rem;background:linear-gradient(90deg,#2563eb,#7c3aed);color:#fff;}
input, textarea, select { color: #eaeaea !important; }
</style>
""", unsafe_allow_html=True)

# -------------------------------
# Session + Login
# -------------------------------
lang = st.sidebar.selectbox("Language", LANGS, index=0)
t = L[lang]
tts_code = TTS_LANG[lang]
st.sidebar.markdown(f"### {t['title']}")

if "auth" not in st.session_state:
    st.session_state.auth = None

def login(username, password):
    # Admin: username must be 'admin' and password 'Dhudhu_1706'
    if username.strip() == "admin" and password == "Dhudhu_1706":
        st.session_state.auth = {"role":"admin", "user":"admin"}
        speak("Admin login successful", tts_code)
        st.rerun()
    else:
        # Patient: username is patient_id; any password
        conn = get_conn(admin=False)
        if not conn:
            st.error("DB connection failed")
            return
        cur = conn.cursor(dictionary=True)
        try:
            # Allow numeric or string id (table uses INT patient_id in your schema)
            try:
                pid = int(username)
                cur.execute("SELECT patient_id, name FROM patient WHERE patient_id=%s LIMIT 1", (pid,))
            except:
                cur.execute("SELECT patient_id, name FROM patient WHERE patient_id=%s LIMIT 1", (username,))
            r = cur.fetchone()
            if r:
                st.session_state.auth = {"role":"patient", "user":str(r["patient_id"]), "name":r["name"]}
                speak("Login successful", tts_code)
                st.rerun()
            else:
                st.warning("Invalid credentials (check patient_id)")
        finally:
            cur.close(); conn.close()

if not st.session_state.auth:
    st.markdown("<div class='glass'>", unsafe_allow_html=True)
    st.subheader(t["login"])
    u = st.text_input(t["username"])
    p = st.text_input(t["password"], type="password")
    if st.button(t["signin"]):
        login(u, p)
    st.markdown("</div>", unsafe_allow_html=True)
    st.stop()

role = st.session_state.auth["role"]

if st.sidebar.button(t["logout"]):
    st.session_state.clear()
    st.rerun()

# -------------------------------
# Navigation
# -------------------------------
menu = [t["patients"], t["predict"], t["verify"], t["alerts"]]
if role == "admin":
    menu.append(t["admin"])
page = st.sidebar.radio("Menu", menu, index=0)

# -------------------------------
# Model loader (lazy)
# -------------------------------
@st.cache_resource
def load_model_pack():
    if not os.path.exists(MODEL_PATH):
        return None, None
    pack = joblib.load(MODEL_PATH)
    iso = joblib.load(ISO_PATH) if os.path.exists(ISO_PATH) else None
    model = pack.get("model", pack) if isinstance(pack, dict) else pack
    pre   = pack.get("preprocessor") if isinstance(pack, dict) else None
    return (model, pre), iso

model_pack, iso_pack = load_model_pack()

# -------------------------------
# Blockchain helpers
# -------------------------------
def compute_hash_from_row(r):
    prev = r.get("previous_hash") or "0"
    s = f"{r.get('patient_id')}{r.get('name')}{r.get('age')}{r.get('gender')}{r.get('ip_address')}{prev}"
    return hashlib.sha256(s.encode()).hexdigest()

# -------------------------------
# Background monitor (alerts + blockchain)
# -------------------------------
stop_flag = False

def monitor_alerts_and_chain(tts_lang):
    """Every 30s: check security_alerts & blockchain integrity."""
    last_seen = 0
    while not stop_flag:
        try:
            conn = get_conn(False)
            if not conn:
                time.sleep(30)
                continue
            cur = conn.cursor(dictionary=True)

            # Check latest alert
            cur.execute("SELECT * FROM security_alerts ORDER BY alert_id DESC LIMIT 1;")
            row = cur.fetchone()
            if row and row["alert_id"] != last_seen:
                last_seen = row["alert_id"]
                msg = f"""
SECURITY ALERT
User: {row.get('user_name')}
Action: {row.get('action')}
Patient ID: {row.get('patient_id')}
Patient Name: {row.get('patient_name')}
Time: {row.get('attempted_time')}
"""
                send_mail("Security Alert - Smart Hepatitis Monitor", msg)
                speak("Unauthorized activity detected", tts_lang)

            # Quick blockchain verify
            cur.execute("SELECT * FROM patient ORDER BY patient_id ASC")
            rows = cur.fetchall()
            prev = "0"
            for r in rows:
                exp = hashlib.sha256(f"{r['patient_id']}{r['name']}{r['age']}{r['gender']}{r['ip_address']}{prev}".encode()).hexdigest()
                if r['blockchain_hash'] != exp:
                    tamper_msg = f"""
BLOCKCHAIN TAMPERING DETECTED
Patient ID: {r['patient_id']}
Name: {r['name']}
Expected: {exp}
Found: {r['blockchain_hash']}
Time: {datetime.now()}
"""
                    send_mail("Blockchain Tampering Detected", tamper_msg)
                    speak("Blockchain tampering detected. Please check dashboard.", tts_lang)
                    break
                prev = r['blockchain_hash'] or prev
            cur.close(); conn.close()
        except Exception as e:
            print("Monitor error:", e)
        time.sleep(30)

# Start monitor thread once for admin sessions
if role == "admin" and "monitor_thread" not in st.session_state:
    th = threading.Thread(target=monitor_alerts_and_chain, args=(tts_code,), daemon=True)
    st.session_state["monitor_thread"] = th
    th.start()

# -------------------------------
# Patients page
# -------------------------------
if page == t["patients"]:

    st.markdown("<div class='glass'>", unsafe_allow_html=True)

    if role == "patient":
        pid = st.session_state.auth["user"]
        conn = get_conn(False)
        if not conn: st.error("DB failed"); st.stop()
        df = pd.read_sql("SELECT * FROM patient WHERE patient_id=%s", conn, params=(pid,))
        conn.close()

        if df.empty:
            st.warning("Record not found"); st.stop()

        rec = df.iloc[0].to_dict()

        st.subheader(f"{t['welcome']} {rec['name']}")
        st.caption(f"{t['ip']}: {get_public_ip()}")

        c1, c2, c3 = st.columns(3)
        c1.metric("Temp (°C)", rec.get("body_temperature"))
        c2.metric("Heart Rate", rec.get("heart_rate"))
        c3.metric("SpO2", rec.get("spo2"))

        st.markdown("#### Vitals & Symptoms")
        symptoms = ['fever','fatigue','abdominal_pain','loss_of_appetite','nausea','vomiting','dark_urine','jaundice']
        vals = [int(rec.get(s, 0) or 0) for s in symptoms]
        fig = go.Figure()
        fig.add_trace(go.Scatterpolar(r=vals, theta=symptoms, fill='toself'))
        fig.update_layout(polar=dict(radialaxis=dict(range=[0,1])), showlegend=False)
        st.plotly_chart(fig, use_container_width=True)

        st.markdown("#### " + t["edit_one_col"])
        field = st.selectbox("Field", ["name","age","gender"])
        value = st.text_input("New value")
        if st.button(t["send_req"]):
            tried_update = False
            update_err = None
            # Attempt UPDATE as readonly (to fire your DB trigger & log alert)
            try:
                conn = get_conn(admin=False)
                if conn:
                    cur = conn.cursor()
                    tried_update = True
                    cur.execute(f"UPDATE patient SET {field}=%s WHERE patient_id=%s", (value, pid))
                    conn.commit()
                    cur.close(); conn.close()
            except Exception as e:
                update_err = str(e)

            body = f"""Patient edit request
Time: {datetime.now()}
Patient ID: {rec['patient_id']}
Patient Name: {rec['name']}
IP: {get_public_ip()}

Requested:
  Field: {field}
  New value: {value}

DB Attempt (should be blocked by trigger/privilege):
  tried_update: {tried_update}
  error_if_any: {update_err}
"""
            ok = send_mail("Patient edit request", body)
            if ok:
                st.success("Request sent to admin")
                speak("Request sent to admin", tts_code)
            else:
                st.error("Failed to notify admin")

    else:
        # Admin list + CRUD
        st.subheader(t["all_patients"])
        conn = get_conn(True)
        if not conn: st.error("Admin DB connect failed"); st.stop()
        q = st.text_input("🔎 " + t["search"])
        if q:
            if q.isdigit():
                df = pd.read_sql("SELECT * FROM patient WHERE patient_id=%s", conn, params=(q,))
            else:
                df = pd.read_sql("SELECT * FROM patient WHERE name LIKE %s", conn, params=(f"%{q}%",))
        else:
            df = pd.read_sql("SELECT * FROM patient LIMIT 10000", conn)
        st.dataframe(df, use_container_width=True, height=480)

        st.markdown("### CRUD")
        tab1, tab2, tab3 = st.tabs([t["insert"], t["update"], t["delete"]])

        with tab1:
            with st.form("ins"):
                name = st.text_input("Name")
                age  = st.number_input(t["age"], 1, 120, 30)
                gender = st.selectbox(t["gender"], ["Male","Female"])
                temp = st.number_input(t["temp"], 34.0, 43.0, 37.0, 0.1)
                hr   = st.number_input(t["hr"], 30, 220, 80)
                spo2 = st.number_input(t["spo2"], 60, 100, 96)
                sub = st.form_submit_button(t["insert"])
                if sub:
                    cur = conn.cursor(dictionary=True)
                    try:
                        cur.execute("SELECT blockchain_hash FROM patient ORDER BY patient_id DESC LIMIT 1")
                        last = cur.fetchone()
                        prev = last["blockchain_hash"] if last else "0"
                        ip = get_public_ip()
                        # For new row patient_id is auto; we still chain using prev
                        rec_s = f"{None}{name}{age}{gender}{ip}{prev}"
                        h = hashlib.sha256(rec_s.encode()).hexdigest()
                        cur.execute("""INSERT INTO patient
                          (name,age,gender,body_temperature,heart_rate,spo2,fever,fatigue,abdominal_pain,loss_of_appetite,nausea,vomiting,dark_urine,jaundice,
                           hepatitis_a_status,risk_score,ip_address,blockchain_hash,previous_hash)
                          VALUES(%s,%s,%s,%s,%s,%s,0,0,0,0,0,0,0,0,0,0,%s,%s,%s)""",
                          (name,age,gender,temp,hr,spo2,ip,h,prev))
                        conn.commit(); st.success("Inserted")
                    except Exception as e:
                        conn.rollback(); st.error(f"Insert failed: {e}")

        with tab2:
            upd_id = st.text_input("Patient ID")
            if upd_id:
                with st.form("upd"):
                    name = st.text_input("Name (new)")
                    age  = st.number_input(t["age"], 1, 120, 30)
                    gender = st.selectbox(t["gender"], ["Male","Female"])
                    temp = st.number_input(t["temp"], 34.0, 43.0, 37.0, 0.1)
                    hr   = st.number_input(t["hr"], 30, 220, 80)
                    spo2 = st.number_input(t["spo2"], 60, 100, 96)
                    sub = st.form_submit_button(t["update"])
                    if sub:
                        cur = conn.cursor()
                        try:
                            cur.execute("""UPDATE patient SET name=%s, age=%s, gender=%s,
                                           body_temperature=%s, heart_rate=%s, spo2=%s
                                           WHERE patient_id=%s""",
                                        (name,age,gender,temp,hr,spo2,upd_id))
                            conn.commit(); st.success("Updated")
                        except Exception as e:
                            conn.rollback(); st.error(f"Update failed: {e}")

        with tab3:
            del_id = st.text_input("Patient ID")
            if st.button(t["delete"]):
                cur = conn.cursor()
                try:
                    cur.execute("DELETE FROM patient WHERE patient_id=%s", (del_id,))
                    conn.commit(); st.success("Deleted")
                except Exception as e:
                    conn.rollback(); st.error(f"Delete failed: {e}")

        conn.close()

    st.markdown("</div>", unsafe_allow_html=True)

# -------------------------------
# Prediction page
# -------------------------------
elif page == t["predict"]:
    st.markdown("<div class='glass'>", unsafe_allow_html=True)
    st.subheader(t["predict"])
    if not model_pack:
        st.warning("Model not found. Train & save to models/ensemble_hepA.joblib")
    else:
        model, pre = model_pack
        c1, c2 = st.columns(2)
        with c1:
            age = st.slider(t["age"], 1, 90, 28)
            gender = st.selectbox(t["gender"], ["Male","Female"])
            temp = st.slider(t["temp"], 34.0, 41.0, 37.2)
            hr   = st.slider(t["hr"], 40, 180, 86)
        with c2:
            spo2 = st.slider(t["spo2"], 70, 100, 96)
            fever = st.selectbox(t["fever"], [0,1], index=0)
            fatigue = st.selectbox(t["fatigue"], [0,1], index=0)
            jaundice = st.selectbox(t["jaundice"], [0,1], index=0)

        if st.button(t["run_pred"]):
            X = pd.DataFrame([{
                "age":age,"gender":gender,"body_temperature":temp,"heart_rate":hr,"spo2":spo2,
                "fever":fever,"fatigue":fatigue,"jaundice":jaundice,
                "abdominal_pain":0,"loss_of_appetite":0,"nausea":0,"vomiting":0,"dark_urine":0
            }])
            try:
                if pre is not None:
                    x = pre.transform(X)
                    prob = model.predict_proba(x)[0][1]
                else:
                    prob = model.predict_proba(X)[0][1]
                st.success(f"Risk Probability: {prob*100:.1f}%")
                speak(f"Risk probability {int(prob*100)} percent", tts_code)
            except Exception as e:
                st.error(f"Prediction error: {e}")
    st.markdown("</div>", unsafe_allow_html=True)

# -------------------------------
# Blockchain verify page
# -------------------------------
elif page == t["verify"]:
    st.markdown("<div class='glass'>", unsafe_allow_html=True)
    st.subheader(t["verify"])
    if st.button(t["verify_btn"]):
        conn = get_conn(False)
        if not conn: st.error("DB failed"); st.stop()
        cur = conn.cursor(dictionary=True)
        cur.execute("SELECT * FROM patient ORDER BY patient_id ASC")
        rows = cur.fetchall()
        cur.close(); conn.close()

        tampered = []
        for r in rows:
            expected = compute_hash_from_row(r)
            if expected != r.get("blockchain_hash"):
                tampered.append(r.get("patient_id"))

        if tampered:
            st.error(f"{t['tamper']}: {tampered}")
            send_mail("Blockchain Tamper Detected",
                      f"Tamper found for patient_ids={tampered}\nTime: {datetime.now()}")
            speak("Blockchain tampering detected. Please check.", tts_code)
        else:
            st.success(t["ok"])
            speak("Blockchain verified", tts_code)
    st.markdown("</div>", unsafe_allow_html=True)

# -------------------------------
# Alerts page
# -------------------------------
elif page == t["alerts"]:
    st.markdown("<div class='glass'>", unsafe_allow_html=True)
    st.subheader(t["alerts_recent"])
    if st.button("🔁 Refresh Alerts"):
        st.rerun()
    conn = get_conn(True)
    if conn:
        try:
            df = pd.read_sql("SELECT * FROM security_alerts ORDER BY attempted_time DESC LIMIT 200", conn)
            if df.empty:
                st.info("No alerts logged yet.")
            else:
                st.dataframe(df, use_container_width=True, height=480)
        except Exception as e:
            st.warning(f"Cannot fetch alerts: {e}")
        finally:
            conn.close()
    else:
        st.error("DB connection failed.")
    st.markdown("</div>", unsafe_allow_html=True)

# -------------------------------
# Admin panel
# -------------------------------
elif page == t["admin"] and role == "admin":
    st.markdown("<div class='glass'>", unsafe_allow_html=True)
    st.subheader(t["admin"])

    colA, colB = st.columns(2)
    with colA:
        if st.button("Ensure helper tables"):
            conn = get_conn(True)
            if not conn: st.error("Admin DB connect failed"); st.stop()
            cur = conn.cursor()
            try:
                cur.execute("""
                CREATE TABLE IF NOT EXISTS security_alerts(
                  alert_id INT AUTO_INCREMENT PRIMARY KEY,
                  user_name VARCHAR(100),
                  attempted_time DATETIME DEFAULT CURRENT_TIMESTAMP,
                  action VARCHAR(255),
                  patient_id INT,
                  patient_name VARCHAR(200),
                  notified TINYINT(1) DEFAULT 0
                ) ENGINE=InnoDB;""")
                cur.execute("""
                CREATE TABLE IF NOT EXISTS patient_predictions(
                  id INT AUTO_INCREMENT PRIMARY KEY,
                  patient_id INT,
                  predicted_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                  anomaly_detected TINYINT(1),
                  hepatitis_prediction TINYINT(1),
                  risk_probability FLOAT
                ) ENGINE=InnoDB;""")
                conn.commit()
                st.success("Tables ensured.")
            except Exception as e:
                conn.rollback(); st.error(e)
            finally:
                cur.close(); conn.close()

    with colB:
        if st.button("Send test mail"):
            if send_mail("Smart Hepatitis Monitor - Test", f"Mail OK at {datetime.now()}"):
                st.success("Mail sent")
            else:
                st.error("Mail failed")

    st.info("Ensure your MySQL triggers are installed to block non-admin UPDATE/DELETE and log to security_alerts.")
    st.markdown("</div>", unsafe_allow_html=True)
