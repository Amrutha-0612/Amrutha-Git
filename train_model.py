"""
train_model.py
Trains a Decision Tree classifier using the real dataset images
plus synthetic augmentation. Saves model + thresholds to model/.
"""

import os, json, pickle, glob
import numpy as np
from PIL import Image
from sklearn.tree import DecisionTreeClassifier
from sklearn.model_selection import train_test_split
from sklearn.metrics import classification_report, confusion_matrix
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

os.makedirs("model", exist_ok=True)
np.random.seed(42)

PATCH_SIZE = 16
PATCH_ELEMENTS = PATCH_SIZE * PATCH_SIZE  # 256


def patch_features(patch):
    """Return (variance, entropy) for a flat 256-element uint8 patch."""
    patch = patch.astype(np.float32)
    mean = patch.mean()
    variance = float(((patch - mean) ** 2).mean())
    counts = np.bincount(patch.astype(np.uint8), minlength=256)
    probs = counts[counts > 0] / PATCH_ELEMENTS
    entropy = float(-np.sum(probs * np.log2(probs)))
    return variance, entropy


def extract_patches_from_dir(directory, label, n_per_image=80):
    """Load every BMP in directory, extract n_per_image random patches."""
    features, labels = [], []
    for fpath in glob.glob(os.path.join(directory, "*.bmp")):
        try:
            arr = np.array(Image.open(fpath).convert("RGB"))
            green = arr[:, :, 1]          # green channel — matches C runtime
            h, w = green.shape
            if h < PATCH_SIZE or w < PATCH_SIZE:
                continue
            for _ in range(n_per_image):
                r = np.random.randint(0, h - PATCH_SIZE)
                c = np.random.randint(0, w - PATCH_SIZE)
                patch = green[r:r+PATCH_SIZE, c:c+PATCH_SIZE].flatten()
                features.append(patch_features(patch))
                labels.append(label)
        except Exception:
            pass
    return features, labels


# ── 1. Real dataset patches ───────────────────────────────────────────────────
BASE_DIR   = os.path.dirname(os.path.abspath(__file__))
CLEAN_DIR  = os.path.join(BASE_DIR, "dataset", "clean")
SP_DIR     = os.path.join(BASE_DIR, "dataset", "corrupted_salt_pepper")
GAUSS_DIR  = os.path.join(BASE_DIR, "dataset", "corrupted_gaussian")

samples, labels = [], []

f0, l0 = extract_patches_from_dir(CLEAN_DIR, 0, n_per_image=100)
f1, l1 = extract_patches_from_dir(SP_DIR,    1, n_per_image=100)
f2, l2 = extract_patches_from_dir(GAUSS_DIR, 2, n_per_image=100)

samples += f0 + f1 + f2
labels  += l0 + l1 + l2

print(f"Real dataset: {len(l0)} clean | {len(l1)} S&P | {len(l2)} Gaussian")

# ── 2. Synthetic augmentation (fills gaps, adds diversity) ────────────────────
N = 2000   # synthetic samples per class

# Class 0 — Clean: smooth, low variance
for _ in range(N):
    base = np.random.randint(60, 200)
    patch = np.clip(base + np.random.normal(0, 4, PATCH_ELEMENTS), 0, 255).astype(np.uint8)
    samples.append(patch_features(patch))
    labels.append(0)

# Class 1 — Salt & Pepper: impulse spikes on smooth base
for _ in range(N):
    base = np.random.randint(60, 200)
    patch = np.clip(base + np.random.normal(0, 6, PATCH_ELEMENTS), 0, 255).astype(np.uint8)
    n_spikes = np.random.randint(15, 55)
    sp_idx = np.random.choice(PATCH_ELEMENTS, size=n_spikes, replace=False)
    patch[sp_idx] = np.random.choice([0, 255], size=n_spikes)
    samples.append(patch_features(patch))
    labels.append(1)

# Class 2 — Gaussian: structured base + moderate additive Gaussian noise
for _ in range(N):
    base = np.random.randint(50, 200)
    # Structured base: smooth gradient or constant region
    gradient = np.linspace(base - 20, base + 20, PATCH_ELEMENTS)
    noise_std = np.random.uniform(15, 40)
    patch = np.clip(gradient + np.random.normal(0, noise_std, PATCH_ELEMENTS), 0, 255).astype(np.uint8)
    samples.append(patch_features(patch))
    labels.append(2)

X = np.array(samples)
y = np.array(labels)
print(f"Total samples: {len(y)}  (synthetic: {3*N})")

# ── 3. Train ──────────────────────────────────────────────────────────────────
X_train, X_test, y_train, y_test = train_test_split(
    X, y, test_size=0.2, random_state=42, stratify=y)

clf = DecisionTreeClassifier(max_depth=6, min_samples_leaf=10, random_state=42)
clf.fit(X_train, y_train)

y_pred = clf.predict(X_test)
report = classification_report(y_test, y_pred,
         target_names=["Clean", "Salt&Pepper", "Gaussian"])
print(report)
print(f"Test Accuracy: {(y_pred == y_test).mean()*100:.2f}%")

# ── 4. Extract primary thresholds from tree ───────────────────────────────────
tree = clf.tree_
feature_names = ["variance", "entropy"]
thresholds = {"entropy_split": None, "variance_split": None}
for node in range(tree.node_count):
    if tree.children_left[node] != tree.children_right[node]:
        feat = feature_names[tree.feature[node]]
        thr  = round(float(tree.threshold[node]), 4)
        if feat == "entropy" and thresholds["entropy_split"] is None:
            thresholds["entropy_split"] = thr
        elif feat == "variance" and thresholds["variance_split"] is None:
            thresholds["variance_split"] = thr

print("Extracted thresholds:", thresholds)

# ── 5. Save ───────────────────────────────────────────────────────────────────
with open("model/dt_model.pkl", "wb") as f:
    pickle.dump(clf, f)
with open("model/thresholds.json", "w") as f:
    json.dump(thresholds, f, indent=2)

# ── 6. Plots ──────────────────────────────────────────────────────────────────
fig, axes = plt.subplots(1, 2, figsize=(14, 5))
fig.patch.set_facecolor("#0e0e1a")
colors = ["#39ff14", "#ff6b35", "#00d4ff"]
cnames = ["Clean", "Salt & Pepper", "Gaussian"]

ax = axes[0]
ax.set_facecolor("#1a1a2e")
for cls in range(3):
    mask = y_train == cls
    ax.scatter(X_train[mask, 0], X_train[mask, 1],
               c=colors[cls], label=cnames[cls], alpha=0.35, s=5)
ax.set_xlabel("Variance", color="white")
ax.set_ylabel("Entropy", color="white")
ax.set_title("Training Data Distribution", color="white")
ax.legend(facecolor="#1a1a2e", labelcolor="white")
ax.tick_params(colors="white")
for spine in ax.spines.values(): spine.set_edgecolor("#333")

ax2 = axes[1]
ax2.set_facecolor("#1a1a2e")
cm = confusion_matrix(y_test, y_pred)
ax2.imshow(cm, cmap="Blues")
ax2.set_xticks([0, 1, 2]); ax2.set_yticks([0, 1, 2])
ax2.set_xticklabels(cnames, color="white", rotation=15)
ax2.set_yticklabels(cnames, color="white")
ax2.set_title("Confusion Matrix", color="white")
for i in range(3):
    for j in range(3):
        ax2.text(j, i, str(cm[i, j]), ha="center", va="center",
                 color="white", fontsize=12, fontweight="bold")
plt.tight_layout()
plt.savefig("model/training_report.png", dpi=120,
            facecolor="#0e0e1a", bbox_inches="tight")
plt.close()

print("Model saved : model/dt_model.pkl")
print("Thresholds  : model/thresholds.json")
print("Plot        : model/training_report.png")
