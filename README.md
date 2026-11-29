# 🧬 IMAGE HEALER — AI-Enhanced Structural Image Diagnostic & Restoration System

A hybrid AI system that automatically detects and removes image noise using a combination of classical signal processing, machine learning, and deep learning techniques.

---

## 🔍 Overview

IMAGE HEALER takes a noisy image as input, classifies the type of noise present, and applies the most appropriate restoration algorithm to produce a clean output image. It supports two types of noise:

| Noise Type | Detection Method | Restoration Method |
|---|---|---|
| Salt & Pepper | Isolation scan + neighbor intensity check | 3×3 Median Filter (C binary) |
| Gaussian | Decision Tree (ML model) | DnCNN — 17-layer residual CNN |

---

## 🏗️ System Architecture

```
Input Image
     │
     ▼
┌─────────────────────────────────┐
│     Phase A: Classification     │
│  1. Isolation scan (S&P check)  │
│  2. Decision Tree ML model      │
│     (variance + entropy)        │
└────────────┬────────────────────┘
             │
     ┌───────┴────────┐
     ▼                ▼
Salt & Pepper      Gaussian
     │                │
     ▼                ▼
3×3 Median        DnCNN CNN
Filter (C)        (17-layer)
     │                │
     └───────┬────────┘
             ▼
     Post-processing
  (Unsharp Mask + CLAHE)
             │
             ▼
       Restored Image
```

### Components

- **Frontend:** Streamlit web application (`app.py`)
- **C Backend:** High-performance median filter via compiled C binary (`src/image_healer.c`)
- **ML Classifier:** Decision Tree trained on variance and Shannon entropy features (`model/dt_model.pkl`)
- **Deep Learning:** DnCNN (Denoising CNN) for Gaussian noise removal (`model/dncnn_25.pth`)
- **Inference Engine:** PyTorch-based DnCNN runner (`dncnn_inference.py`)

---

## 🧠 How It Works

### Step 1 — Noise Classification

The system first checks for Salt & Pepper noise using an **isolation scan**:
- Counts extreme pixels (value = 0 or 255) across the whole image
- Applies morphological erosion to check if extreme pixels are isolated (S&P characteristic)
- Checks neighbor intensity: S&P neighbors are mid-range (30–225), Gaussian clipping neighbors are near-extreme

If not detected as S&P, a **Decision Tree** classifies using:
- **Texture Variance** — computed from a 16×16 center patch
- **Shannon Entropy** — computed from the same patch

### Step 2 — Restoration

**Salt & Pepper → Median Filter**
- Processed at original resolution using the compiled C binary
- 3×3 kernel replaces each pixel with the median of its neighbors
- Preserves edges while eliminating isolated noise spikes

**Gaussian → DnCNN**
- 17-layer residual CNN architecture
- Residual learning: `clean = noisy − predicted_noise`
- Trained on BSD400 dataset with σ=25 noise level

### Step 3 — Post-processing
- **Unsharp Masking** — enhances edges and fine details
- **CLAHE** (Contrast Limited Adaptive Histogram Equalization) — improves local contrast

### Step 4 — Quality Metrics
The app displays 6 quality metrics after restoration:
- Noise Reduction %
- Input / Output Noise Level
- PSNR (Peak Signal-to-Noise Ratio)
- Input Sharpness
- Sharpness Change %

---

## 🚀 Running Locally

### Prerequisites

- Python 3.9+
- GCC (for compiling the C backend on Linux/Mac)
- Windows: pre-compiled `src/image_healer.exe` is used automatically

### Installation

```bash
git clone https://github.com/YOUR_USERNAME/image-healer.git
cd image-healer
pip install -r requirements.txt
```

### Compile C Backend (Linux/Mac only)

```bash
gcc -O2 -o src/image_healer src/image_healer.c src/analysis.c src/logic.c src/spectral.c -lm
```

> On Windows, the pre-compiled `image_healer.exe` is used automatically.

### Run the App

```bash
streamlit run app.py
```

Open `http://localhost:8501` in your browser.

---

## 📁 Project Structure

```
image-healer/
├── app.py                  # Streamlit frontend (main application)
├── dncnn_inference.py      # DnCNN PyTorch inference engine
├── train_model.py          # Decision Tree training script
├── requirements.txt        # Python dependencies
├── packages.txt            # System packages (gcc for Streamlit Cloud)
├── src/
│   ├── image_healer.c      # Main C entry point + BMP I/O
│   ├── analysis.c / .h     # Image analysis functions
│   ├── logic.c / .h        # Noise removal logic
│   └── spectral.c / .h     # Spectral processing
└── model/
    ├── dt_model.pkl        # Trained Decision Tree classifier
    ├── thresholds.json     # Classification thresholds
    └── dncnn_25.pth        # DnCNN weights (σ=25 Gaussian)
```

---

## 📦 Dependencies

| Package | Purpose |
|---|---|
| streamlit | Web application framework |
| numpy | Numerical computing |
| pillow | Image loading and saving |
| opencv-python-headless | Image processing operations |
| scikit-learn | Decision Tree classifier |
| torch / torchvision | DnCNN deep learning inference |
| scipy | Signal processing utilities |
| matplotlib | Visualization and plots |

---

## 🌐 Live Demo

Deployed on Streamlit Community Cloud:
👉 **[your-app-name.streamlit.app](https://your-app-name.streamlit.app)**

---

## 👩‍💻 Team

Developed as part of an academic project on AI-Enhanced Image Restoration.
