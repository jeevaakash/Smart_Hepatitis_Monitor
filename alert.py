import time
import mysql.connector
import smtplib
from email.mime.text import MIMEText
import re

# --- Database connection ---
db = mysql.connector.connect(
    host="localhost",
    user="admin_user",
    password="Dhudhu_1706",
    database="hepatitis_monitor"
)
cursor = db.cursor(dictionary=True)

# --- Email Setup (Gmail SMTP) ---
EMAIL_ADDRESS = "ushagopalakrishnan078@gmail.com"
EMAIL_PASSWORD = "ljfm ylaz ycup vxsy"  # use Gmail App Password
ADMIN_EMAIL = "ushagopalakrishnan078@gmail.com"

# --- SMS via Email Gateway ---
PHONE_NUMBER = "9384628357"
SMS_GATEWAY = f"{9384628357}@airtelmail.com"  # change based on carrier

last_checked_id = 0

print("Monitoring unauthorized activity...")

while True:
    cursor.execute("SELECT * FROM security_alerts WHERE id > %s ORDER BY id ASC", (last_checked_id,))
    alerts = cursor.fetchall()

    for alert in alerts:
        tampered_patient_id = alert.get("patient_id")
        tampered_patient_name = alert.get("patient_name")

        # Try to identify patient ID from action message
        if not tampered_patient_id and "patient_id" in alert["action"].lower():
            match = re.search(r'patient_id\s*=\s*(\d+)', alert["action"])
            if match:
                tampered_patient_id = match.group(1)
                cursor.execute("SELECT name FROM patients WHERE id = %s", (tampered_patient_id,))
                patient = cursor.fetchone()
                if patient:
                    tampered_patient_name = patient["name"]

        # --- Compose the alert message ---

        alert_msg = f"""
SECURITY ALERT 
Unauthorized modification detected!

User: {alert['user_name']}
Time: {alert['attempted_time']}
Action: {alert['action']}
Patient ID: {tampered_patient_id if tampered_patient_id else 'Unknown'}
Patient Name: {tampered_patient_name if tampered_patient_name else 'Unknown'}
        """

        if tampered_patient_id and tampered_patient_name:
            alert_msg += f"\nTampered Patient ID: {tampered_patient_id}\nPatient Name: {tampered_patient_name}\n"

        alert_msg += "\nImmediate investigation is required!"

        print(alert_msg)

        # --- Email + SMS Setup ---
        msg = MIMEText(alert_msg)
        msg["Subject"] = "Database Tampering Detected!"
        msg["From"] = EMAIL_ADDRESS
        msg["To"] = f"{ADMIN_EMAIL}, {SMS_GATEWAY}"

        try:
            with smtplib.SMTP_SSL("smtp.gmail.com", 465) as server:
                server.login(EMAIL_ADDRESS, EMAIL_PASSWORD)
                server.send_message(msg)
            print("Email sent successfully!")
        except Exception as e:
            print("Failed to send alert:", e)

        last_checked_id = alert["id"]

    time.sleep(10)
