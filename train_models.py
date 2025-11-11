import pandas as pd
import numpy as np
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.compose import ColumnTransformer
from sklearn.pipeline import Pipeline
from sklearn.ensemble import RandomForestClassifier, IsolationForest, VotingClassifier
from xgboost import XGBClassifier
from sklearn.metrics import accuracy_score, classification_report
from imblearn.over_sampling import SMOTE
import joblib
import os

# -------------------------------
# Load dataset
# -------------------------------
df = pd.read_csv("patients.csv")
print(f"Dataset loaded: {df.shape}")

# Drop blockchain columns (not features)
df = df.drop(["blockchain_hash", "previous_hash", "ip_address", "patient_id", "name"], axis=1)

# Normalize categorical column
df["gender"] = df["gender"].str.strip().str.lower()

# -------------------------------
# Define features and target
# -------------------------------
X = df.drop("hepatitis_a_status", axis=1)
y = df["hepatitis_a_status"]

print("\n Target distribution:")
print(y.value_counts(normalize=True).rename("proportion"))

# -------------------------------
# Handle imbalance with SMOTE
# -------------------------------
print("\n Applying SMOTE balancing...")

# Encode categorical (temporarily numeric for SMOTE)
X_temp = X.copy()
X_temp["gender"] = X_temp["gender"].map({"male": 0, "female": 1})

smote = SMOTE(random_state=42)
X_bal, y_bal = smote.fit_resample(X_temp, y)

# Reconvert gender column to category (for pipeline)
X_bal["gender"] = X_bal["gender"].map({0: "male", 1: "female"})

print("After SMOTE:", np.bincount(y_bal))

# -------------------------------
# Train-Test Split
# -------------------------------
X_train, X_test, y_train, y_test = train_test_split(X_bal, y_bal, test_size=0.2, random_state=42)

# -------------------------------
# Build Preprocessing + Model Pipeline
# -------------------------------
num_cols = X.select_dtypes(include=['int64', 'float64']).columns.tolist()
cat_cols = X.select_dtypes(include=['object']).columns.tolist()

preprocessor = ColumnTransformer(
    transformers=[
        ('cat', OneHotEncoder(handle_unknown='ignore'), cat_cols),
        ('num', StandardScaler(), num_cols)
    ]
)

# Models
rf = RandomForestClassifier(n_estimators=300, max_depth=10, random_state=42)
pos_weight = (y == 0).sum() / (y == 1).sum()
xgb = XGBClassifier(
    use_label_encoder=False,
    eval_metric='logloss',
    scale_pos_weight=pos_weight,
    n_estimators=200,
    max_depth=8,
    learning_rate=0.1,
    subsample=0.8,
    colsample_bytree=0.8,
    random_state=42
)

ensemble = VotingClassifier(estimators=[('rf', rf), ('xgb', xgb)], voting='soft')

pipeline = Pipeline(steps=[
    ('preprocess', preprocessor),
    ('model', ensemble)
])

# -------------------------------
# Train Model
# -------------------------------
pipeline.fit(X_train, y_train)
y_pred = pipeline.predict(X_test)

print("\n Training Completed.")
print("Accuracy:", round(accuracy_score(y_test, y_pred) * 100, 2), "%")
print("\nClassification Report:\n", classification_report(y_test, y_pred))

# -------------------------------
# Isolation Forest for vitals anomaly
# -------------------------------
vital_cols = ["body_temperature", "heart_rate", "spo2"]
iso = IsolationForest(contamination=0.03, random_state=42)
iso.fit(df[vital_cols])

# -------------------------------
# Save Models
# -------------------------------
os.makedirs("models", exist_ok=True)

joblib.dump({
    "model": pipeline,
    "features": X.columns.tolist()
}, "models/ensemble_hepA.joblib")

joblib.dump({
    "iso": iso,
    "vital_cols": vital_cols
}, "models/iso_vitals.joblib")

print("\n Models saved successfully in 'models/' folder.")
print(" - ensemble_hepA.joblib (Hepatitis Prediction)")
print(" - iso_vitals.joblib (Vitals Anomaly Detection)")
