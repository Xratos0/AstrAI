import sys
from pathlib import Path
import pandas as pd
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from sklearn.model_selection import GroupShuffleSplit
from sklearn.metrics import classification_report, roc_auc_score, confusion_matrix, ConfusionMatrixDisplay
import xgboost as xgb
import joblib

if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

BASE_DIR = Path(__file__).resolve().parent

print("=" * 60)
print("AstrAI: Ötegezegen Sınıflandırma Modelini Eğitiyor (GroupSplit)")
print("=" * 60)

# 1. NASA Exoplanet Archive'dan Gerçek Etiketli Veri Setini İndir (Yıldız sızıntısını önlemek için kepid dahil)
url = (
    "https://exoplanetarchive.ipac.caltech.edu/TAP/sync?"
    "query=select+kepid,koi_disposition,koi_period,koi_duration,koi_depth,koi_prad,"
    "koi_teq,koi_insol,koi_model_snr,koi_steff,koi_slogg,koi_srad+from+cumulative&format=csv"
)

print("[1/5] NASA Exoplanet Archive'dan 9.500+ etiketli KOI verisi çekiliyor...")
df = pd.read_csv(url)

# 2. Veri Ön İşleme (Preprocessing)
print("[2/5] Veri temizleniyor ve filtreleniyor...")
df = df[df['koi_disposition'].isin(['CONFIRMED', 'FALSE POSITIVE'])].copy()
df['target'] = (df['koi_disposition'] == 'CONFIRMED').astype(int)

feature_cols = [
    'koi_period',     # Yörünge periyodu (gün)
    'koi_duration',   # Geçiş süresi (saat)
    'koi_depth',      # Geçiş derinliği (ppm)
    'koi_prad',       # Gezegen yarıçapı (Dünya yarıçapı cinsinden)
    'koi_teq',        # Denge sıcaklığı (Kelvin)
    'koi_insol',      # Yıldızdan alınan ışınım akısı (Güneş = 1)
    'koi_model_snr',  # Sinyal-gürültü oranı (SNR)
    'koi_steff',      # Yıldızın etkin sıcaklığı (K)
    'koi_slogg',      # Yıldızın yüzey çekimi (log g)
    'koi_srad'        # Yıldızın yarıçapı (Güneş yarıçapı cinsinden)
]

X = df[feature_cols].copy()
y = df['target'].copy()
groups = df['kepid'].copy()

# 3. Yıldız Bazlı Gruplanmış Bölme (Aynı yıldızın gezegenleri hem Train hem Test'e düşemez!)
gss = GroupShuffleSplit(n_splits=1, test_size=0.20, random_state=42)
train_idx, test_idx = next(gss.split(X, y, groups=groups))

X_train, X_test = X.iloc[train_idx].copy(), X.iloc[test_idx].copy()
y_train, y_test = y.iloc[train_idx].copy(), y.iloc[test_idx].copy()

print(f"-> Eğitim Kümesi: {len(X_train)} aday ({groups.iloc[train_idx].nunique()} benzersiz yıldız)")
print(f"-> Test Kümesi  : {len(X_test)} aday ({groups.iloc[test_idx].nunique()} benzersiz yıldız)")

# Veri sızıntısını (Data Leakage) önlemek için medyanı sadece X_train üzerinden hesapla
train_medians = X_train.median()
X_train = X_train.fillna(train_medians)
X_test = X_test.fillna(train_medians)

# Sınıf dengesizliği (Class Imbalance) ağırlığı
neg_count = int((y_train == 0).sum())
pos_count = int((y_train == 1).sum())
scale_pos = float(neg_count / max(1, pos_count))

# 4. XGBoost Modelini Eğit
print("[3/5] XGBoost Sınıflandırıcı optimize ediliyor ve eğitiliyor...")
model = xgb.XGBClassifier(
    n_estimators=350,
    max_depth=5,
    learning_rate=0.04,
    subsample=0.8,
    colsample_bytree=0.8,
    scale_pos_weight=scale_pos,
    random_state=42,
    eval_metric='logloss'
)

model.fit(X_train, y_train)

# 5. Modeli Değerlendir
print("[4/5] Model yıldız-bağımsız test kümesinde doğrulanıyor...")
y_pred = model.predict(X_test)
y_prob = model.predict_proba(X_test)[:, 1]

auc_score = roc_auc_score(y_test, y_prob)
print("\n" + "=" * 50)
print(f"YILDIZ-BAĞIMSIZ ROC-AUC SKORU : %{auc_score * 100:.2f}")
print("=" * 50)
print(classification_report(y_test, y_pred, target_names=['FALSE POSITIVE', 'CONFIRMED']))

# Karmaşıklık Matrisini (Confusion Matrix) Çiz ve Kaydet
cm = confusion_matrix(y_test, y_pred)
disp = ConfusionMatrixDisplay(confusion_matrix=cm, display_labels=['Sahte Pozitif', 'Onaylı Gezegen'])
disp.plot(cmap="Blues")
plt.title(f"AstrAI ML Sınıflandırıcı - Doğruluk Matrisi (AUC: %{auc_score * 100:.1f})")
plt.tight_layout()
cm_path = BASE_DIR / "model_performance_cm.png"
plt.savefig(cm_path, dpi=150)
plt.close()

# 6. Modeli ve Medyan Değerlerini Diske Kaydet
joblib.dump(model, BASE_DIR / "exoplanet_classifier.pkl")
joblib.dump(feature_cols, BASE_DIR / "feature_names.pkl")
joblib.dump(train_medians.to_dict(), BASE_DIR / "feature_medians.pkl")

print(f"\n[5/5] BAŞARILI: Model '{BASE_DIR / 'exoplanet_classifier.pkl'}' olarak kaydedildi!")
print(f"[+] Performans grafiği kaydedildi: {cm_path}")