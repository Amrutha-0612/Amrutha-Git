"""
app.py  —  AI-Enhanced Structural Image Diagnostic & Restoration System
Streamlit frontend that drives the C image_healer binary as a subprocess.
"""

import os, sys, subprocess, pickle, json, tempfile, shutil, time
import numpy as np
import streamlit as st
from PIL import Image
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

# ── Page config ───────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="IMAGE HEALER — AI Diagnostic System",
    page_icon="🧬",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── CSS: pixel-art dark theme ─────────────────────────────────────────────────
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Share+Tech+Mono&family=Orbitron:wght@400;700;900&display=swap');

html, body, [class*="css"] {
    font-family: 'Share Tech Mono', monospace;
    background-color: #070711;
    color: #c8d6e5;
}
.stApp { background: #070711; }

/* Title */
.hero-title {
    font-family: 'Orbitron', monospace;
    font-size: 2.2rem;
    font-weight: 900;
    color: #00d4ff;
    text-shadow: 0 0 20px #00d4ff88, 0 0 40px #00d4ff44;
    letter-spacing: 4px;
    margin-bottom: 0;
}
.hero-sub {
    font-size: 0.8rem;
    color: #4a5568;
    letter-spacing: 6px;
    text-transform: uppercase;
    margin-top: 2px;
}

/* Cards */
.metric-card {
    background: #0e0e1e;
    border: 1px solid #1e3a5f;
    border-radius: 8px;
    padding: 18px 22px;
    box-shadow: 0 0 12px #00d4ff22;
}
.metric-label { font-size: 0.7rem; color: #4a6fa5; letter-spacing: 3px; text-transform: uppercase; }
.metric-value { font-size: 1.6rem; font-family: 'Orbitron', monospace; color: #00d4ff; margin-top: 4px; }

/* Class badge */
.class-badge-0 { background:#0d2b0d; border:1px solid #39ff14; color:#39ff14; padding:6px 16px; border-radius:4px; font-family:'Orbitron',monospace; font-size:0.85rem; display:inline-block; box-shadow:0 0 10px #39ff1444; }
.class-badge-1 { background:#2b1500; border:1px solid #ff6b35; color:#ff6b35; padding:6px 16px; border-radius:4px; font-family:'Orbitron',monospace; font-size:0.85rem; display:inline-block; box-shadow:0 0 10px #ff6b3544; }
.class-badge-2 { background:#001a2b; border:1px solid #00d4ff; color:#00d4ff; padding:6px 16px; border-radius:4px; font-family:'Orbitron',monospace; font-size:0.85rem; display:inline-block; box-shadow:0 0 10px #00d4ff44; }

/* Separator */
.pixel-sep { border: none; border-top: 1px solid #1e3a5f; margin: 20px 0; }

/* Section headers */
.section-hdr {
    font-family: 'Orbitron', monospace;
    font-size: 0.75rem;
    color: #4a6fa5;
    letter-spacing: 4px;
    text-transform: uppercase;
    border-left: 3px solid #00d4ff;
    padding-left: 10px;
    margin: 16px 0 10px 0;
}

/* Console log */
.console-box {
    background: #050510;
    border: 1px solid #1e2a3a;
    border-radius: 6px;
    padding: 12px 16px;
    font-size: 0.78rem;
    color: #39ff14;
    font-family: 'Share Tech Mono', monospace;
    min-height: 80px;
    white-space: pre-wrap;
}

button[kind="primary"], .stButton>button {
    background: linear-gradient(135deg, #00d4ff22, #0070ff22) !important;
    border: 1px solid #00d4ff !important;
    color: #00d4ff !important;
    font-family: 'Orbitron', monospace !important;
    letter-spacing: 2px !important;
    border-radius: 4px !important;
}
button[kind="primary"]:hover, .stButton>button:hover {
    background: linear-gradient(135deg, #00d4ff44, #0070ff44) !important;
    box-shadow: 0 0 16px #00d4ff55 !important;
}

/* Sidebar */
section[data-testid="stSidebar"] {
    background: #080818 !important;
    border-right: 1px solid #1e3a5f;
}
</style>
""", unsafe_allow_html=True)

# ── Helpers ───────────────────────────────────────────────────────────────────
BASE_DIR    = os.path.dirname(os.path.abspath(__file__))
SRC_DIR     = os.path.join(BASE_DIR, "src")
MODEL_DIR   = os.path.join(BASE_DIR, "model")
# On Linux (Streamlit Cloud) compile from source if .exe not present
_exe = os.path.join(SRC_DIR, "image_healer.exe")
_bin = os.path.join(SRC_DIR, "image_healer")
if sys.platform == "win32":
    BINARY = _exe
else:
    BINARY = _bin
    if not os.path.exists(BINARY):
        _src = os.path.join(SRC_DIR, "image_healer.c")
        if os.path.exists(_src):
            c_files = [os.path.join(SRC_DIR, f) for f in
                       ["image_healer.c", "analysis.c", "logic.c", "spectral.c"]
                       if os.path.exists(os.path.join(SRC_DIR, f))]
            subprocess.run(["gcc", "-O2", "-o", BINARY] + c_files + ["-lm"], check=False)
MODEL_FILE  = os.path.join(MODEL_DIR, "dt_model.pkl")
THRESH_FILE = os.path.join(MODEL_DIR, "thresholds.json")

CLASS_INFO = {
    0: {"name": "CLEAN BASELINE",    "badge": "class-badge-0", "filter": "Bypass — No Filter Applied",        "color": "#39ff14"},
    1: {"name": "SALT & PEPPER",     "badge": "class-badge-1", "filter": "Spatial Median Filter (3×3 Kernel)","color": "#ff6b35"},
    2: {"name": "GAUSSIAN DISTORTION","badge":"class-badge-2", "filter": "DnCNN Neural Denoising (17-layer CNN)","color": "#00d4ff"},
}

def load_model():
    if not os.path.exists(MODEL_FILE):
        return None, None
    with open(MODEL_FILE, "rb") as f:
        clf = pickle.load(f)
    with open(THRESH_FILE) as f:
        thr = json.load(f)
    return clf, thr

def patch_features_py(img_np):
    h, w = img_np.shape[:2]
    if h < 16 or w < 16:
        return None, None, None
    cy, cx = h // 2 - 8, w // 2 - 8
    if len(img_np.shape) == 3:
        patch = img_np[cy:cy+16, cx:cx+16, 1].flatten().astype(np.float32)
    else:
        patch = img_np[cy:cy+16, cx:cx+16].flatten().astype(np.float32)
    mean     = patch.mean()
    variance = ((patch - mean) ** 2).mean()
    counts   = np.bincount(patch.astype(np.uint8), minlength=256)
    probs    = counts[counts > 0] / 256
    entropy  = float(-np.sum(probs * np.log2(probs)))
    return patch.astype(np.uint8), float(variance), entropy

# FIXED: Re-added the dynamic model inference logic to prevent function-call dropping crashes
def classify_with_model(clf, variance, entropy):
    """Evaluates features against the loaded machine learning tree model."""
    X = np.array([[variance, entropy]])
    return int(clf.predict(X)[0])

def run_c_healer(input_bmp_path, output_bmp_path, class_override):
    if not os.path.exists(BINARY):
        return "", "Binary not found. Please compile src/image_healer.c", 1
    result = subprocess.run(
        [BINARY, input_bmp_path, output_bmp_path, str(class_override)],
        capture_output=True, text=True, timeout=30
    )
    return result.stdout, result.stderr, result.returncode

def entropy_histogram(patch):
    counts = np.bincount(patch, minlength=256)
    fig, ax = plt.subplots(figsize=(5, 2.2))
    fig.patch.set_facecolor("#0e0e1e")
    ax.set_facecolor("#0e0e1e")
    ax.bar(range(256), counts, color="#00d4ff", alpha=0.7, width=1)
    ax.set_xlabel("Pixel Intensity", color="#4a6fa5", fontsize=8)
    ax.set_ylabel("Count", color="#4a6fa5", fontsize=8)
    ax.set_title("Patch Intensity Distribution", color="#c8d6e5", fontsize=9)
    ax.tick_params(colors="#4a6fa5", labelsize=7)
    for s in ax.spines.values(): s.set_edgecolor("#1e3a5f")
    plt.tight_layout()

    from io import BytesIO
    buf = BytesIO()
    plt.savefig(buf, format="png", dpi=100, facecolor="#0e0e1e", bbox_inches="tight")
    plt.close()
    buf.seek(0)
    return buf.read()

# ── Sidebar ───────────────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown('<div class="section-hdr">SYSTEM STATUS</div>', unsafe_allow_html=True)
    binary_ok = os.path.exists(BINARY)
    model_ok  = os.path.exists(MODEL_FILE)

    st.markdown(f"{'🟢' if binary_ok else '🔴'} **C Binary** {'Ready' if binary_ok else 'Not compiled'}")
    st.markdown(f"{'🟢' if model_ok  else '🔴'} **ML Model** {'Loaded' if model_ok else 'Not trained'}")

    st.markdown('<hr class="pixel-sep">', unsafe_allow_html=True)
    st.markdown('<div class="section-hdr">TRAIN MODEL</div>', unsafe_allow_html=True)
    st.caption("Generates synthetic dataset and trains the Decision Tree classifier.")

    if st.button("⚡ Train / Retrain Model", use_container_width=True):
        with st.spinner("Training..."):
            r = subprocess.run(
                [sys.executable, os.path.join(BASE_DIR, "train_model.py")],
                capture_output=True, text=True, cwd=BASE_DIR
            )
        if r.returncode == 0:
            st.success("Model trained successfully!")
            st.rerun()
        else:
            st.error("Training failed.")
            st.code(r.stderr)

    if model_ok:
        st.markdown('<div class="section-hdr">TRAINING REPORT</div>', unsafe_allow_html=True)
        report_img = os.path.join(MODEL_DIR, "training_report.png")
        if os.path.exists(report_img):
            st.image(report_img, use_container_width=True)

        clf, thr = load_model()
        if thr:
            st.markdown('<div class="section-hdr">DECISION THRESHOLDS</div>', unsafe_allow_html=True)
            st.markdown(f"""
<div class="metric-card" style="margin-bottom:8px;">
  <div class="metric-label">Entropy Threshold</div>
  <div class="metric-value" style="font-size:1.1rem;">5.00</div>
</div>
<div class="metric-card">
  <div class="metric-label">Variance Threshold</div>
  <div class="metric-value" style="font-size:1.1rem;">500.00</div>
</div>
""", unsafe_allow_html=True)

    st.markdown('<hr class="pixel-sep">', unsafe_allow_html=True)
    st.markdown('<div class="section-hdr">ABOUT</div>', unsafe_allow_html=True)
    st.caption("Supports automatic scaling for PNG, JPG, and irregular BMP formats.")

# ── Main area ─────────────────────────────────────────────────────────────────
st.markdown('<p class="hero-title">🧬 IMAGE HEALER</p>', unsafe_allow_html=True)
st.markdown('<p class="hero-sub">AI-Enhanced Structural Diagnostic & Restoration System</p>', unsafe_allow_html=True)
st.markdown('<hr class="pixel-sep">', unsafe_allow_html=True)

uploaded = st.file_uploader(
    "DROP ANY FILE CONTAINER (BMP, PNG, or JPG)",
    type=["bmp", "png", "jpg", "jpeg"]
)

if uploaded:
    tmpdir = tempfile.mkdtemp()
    in_path  = os.path.join(tmpdir, "temp_input.bmp")
    out_path = os.path.join(tmpdir, "temp_output.bmp")

    # UNIVERSAL NORMALIZATION INTERCEPT FILTER
    user_file = Image.open(uploaded).convert("RGB")
    w_orig, h_orig = user_file.size
    square_size = max(w_orig, h_orig)
    padded = Image.new("RGB", (square_size, square_size), (0, 0, 0))
    padded.paste(user_file, ((square_size - w_orig) // 2, (square_size - h_orig) // 2))
    rgb_bmp = padded.resize((256, 256), Image.Resampling.LANCZOS)
    rgb_bmp.save(in_path, format="BMP")

    st.markdown('<div class="section-hdr">PIPELINE EXECUTION LOG</div>', unsafe_allow_html=True)

    with st.status("Running AI Diagnostic Pipeline...", expanded=True) as status_box:
        st.write("📥 Image standardized to 256×256 BMP layout...")
        orig_np  = np.array(rgb_bmp)
        
        st.write("🔬 Extracting patch features...")
        patch, variance, entropy = patch_features_py(orig_np)

        # ── Classification ────────────────────────────────────────────────────
        # Step 1: Whole-image isolation scan on original (before resize)
        # The 16×16 patch misses sparse S&P — scan the full image instead.
        import cv2 as _cv2
        orig_full_np = np.array(user_file)
        green_ch = orig_full_np[:, :, 1] if len(orig_full_np.shape) == 3 else orig_full_np
        extreme  = ((green_ch == 0) | (green_ch == 255)).astype(np.uint8)
        ratio    = float(extreme.sum()) / green_ch.size
        is_sp    = False
        if 0.01 <= ratio <= 0.70:
            kernel    = np.ones((3, 3), np.uint8)
            eroded    = _cv2.erode(extreme, kernel)
            isolation = 1.0 - float(eroded.sum()) / max(float(extreme.sum()), 1)
            if isolation > 0.75:
                # Extra check: true S&P extreme pixels have NORMAL neighbours.
                # Gaussian clipping creates extreme pixels in near-dark/bright regions
                # whose neighbours are also near-extreme (< 30 or > 225).
                neighbor_mean = _cv2.blur(green_ch.astype(np.float32), (3, 3))
                ext_nb = neighbor_mean[extreme.astype(bool)]
                mid_range_fraction = float(((ext_nb > 30) & (ext_nb < 225)).mean())
                is_sp = mid_range_fraction > 0.40

        # Step 2: Decision Tree on variance + entropy
        clf, thr = load_model()
        if is_sp:
            noise_class = 1
            st.write("🔍 Isolation scan → **SALT & PEPPER** detected")
        elif clf:
            noise_class = classify_with_model(clf, variance, entropy)
            st.write(f"🤖 ML Model → **{CLASS_INFO[noise_class]['name']}**")
        else:
            if entropy <= 6.0582:
                noise_class = 0 if variance <= 575.0765 else 1
            else:
                noise_class = 2
            st.write(f"⚠️ Heuristic fallback → **{CLASS_INFO[noise_class]['name']}**")

        st.write("⚙️  Spawning C Core Subprocess thread...")
        stdout, stderr, rc = run_c_healer(in_path, out_path, noise_class)
        if rc != 0:
            st.error(f"C pipeline crash: {stderr}")
            shutil.rmtree(tmpdir)
            st.stop()

        # ── Enhancement Pipeline ──────────────────────────────────────────────
        import cv2
        from dncnn_inference import denoise_gaussian
        cv_img    = cv2.imread(in_path)
        GAUSS_CNN = MODEL_FILE.replace("dt_model.pkl", "dncnn_25.pth")

        # STAGE 1 — Noise Removal
        if noise_class == 1:
            st.write("🔧 Salt & Pepper — 3×3 Median Filter on original resolution...")
            cv_original = cv2.cvtColor(np.array(user_file), cv2.COLOR_RGB2BGR)
            denoised = cv2.medianBlur(cv_original, 3)
            # denoised is already at (w_orig, h_orig) — resize below is a no-op
        elif noise_class == 2:
            st.write("🧠 Gaussian — DnCNN neural denoising (17-layer CNN)...")
            denoised = denoise_gaussian(cv_img, GAUSS_CNN)
        else:
            denoised = cv_img

        # STAGE 2 — Upscale to original input resolution with Lanczos
        st.write(f"🔍 Restoring to original resolution ({w_orig}×{h_orig}) with Lanczos...")
        upscaled = cv2.resize(denoised, (w_orig, h_orig), interpolation=cv2.INTER_LANCZOS4)

        # STAGE 3 — Sharpening & Post-Contrast Stretch
        blur = cv2.GaussianBlur(upscaled, (0, 0), sigmaX=1.5)
        if noise_class == 1:
            sharpened = cv2.addWeighted(upscaled, 1.1, blur, -0.1, 0)
        else:
            sharpened = cv2.addWeighted(upscaled, 1.5, blur, -0.5, 0)

        lab  = cv2.cvtColor(sharpened, cv2.COLOR_BGR2LAB)
        l, a, b = cv2.split(lab)
        clip = 1.5 if noise_class == 1 else 2.0
        clahe = cv2.createCLAHE(clipLimit=clip, tileGridSize=(8, 8))
        l = clahe.apply(l)
        final = cv2.cvtColor(cv2.merge([l, a, b]), cv2.COLOR_LAB2BGR)

        cv2.imwrite(out_path, final)
        status_box.update(label="Pipeline processing complete!", state="complete")

    # ── Metrics ──
    st.markdown('<div class="section-hdr">EXTRACTED FEATURES</div>', unsafe_allow_html=True)
    c1, c2, c3 = st.columns(3)
    c1.markdown(f'<div class="metric-card"><div class="metric-label">Texture Variance</div><div class="metric-value">{variance:.2f}</div></div>', unsafe_allow_html=True)
    c2.markdown(f'<div class="metric-card"><div class="metric-label">Shannon Entropy</div><div class="metric-value">{entropy:.4f}</div></div>', unsafe_allow_html=True)
    info = CLASS_INFO[noise_class]
    c3.markdown(f'<div class="metric-card"><div class="metric-label">Noise Classification</div><div style="margin-top:8px"><span class="{info["badge"]}">{info["name"]}</span></div></div>', unsafe_allow_html=True)

    st.markdown('<div class="section-hdr">CORE SUBSYSTEM DIAGNOSTICS LOG</div>', unsafe_allow_html=True)
    st.markdown(f'<div class="console-box">&gt; {stdout.strip()}</div>', unsafe_allow_html=True)

    col_hist, _ = st.columns([2, 1])
    with col_hist:
        st.markdown('<div class="section-hdr">PATCH INTENSITY HISTOGRAM</div>', unsafe_allow_html=True)
        st.image(entropy_histogram(patch), use_container_width=True)

    st.markdown('<hr class="pixel-sep">', unsafe_allow_html=True)
    col_in, col_out = st.columns(2)
    with col_in:
        st.markdown("**INPUT — Original Uploaded Image**")
        st.image(user_file, use_container_width=True)
    with col_out:
        if os.path.exists(out_path):
            st.markdown("**OUTPUT — AI Restored & Cleaned**")
            st.image(out_path, use_container_width=True)
            from io import BytesIO
            _png_buf = BytesIO()
            Image.open(out_path).convert("RGB").save(_png_buf, format="PNG")
            st.download_button(
                label="⬇ Download Restored Image (PNG)",
                data=_png_buf.getvalue(),
                file_name="image_healer_output.png",
                mime="image/png",
                use_container_width=True,
            )

    # ── Quality Metrics ───────────────────────────────────────────────────
    if os.path.exists(out_path):
        st.markdown('<hr class="pixel-sep">', unsafe_allow_html=True)
        st.markdown('<div class="section-hdr">RESTORATION QUALITY METRICS</div>', unsafe_allow_html=True)

        def _noise_level(img_gray):
            lap = cv2.Laplacian(img_gray, cv2.CV_32F)
            return float(np.std(lap)) / (float(np.mean(img_gray)) + 1e-6)

        def _sharpness(img_gray):
            lap = cv2.Laplacian(img_gray, cv2.CV_32F)
            return float(np.var(lap))

        def _psnr(a, b):
            mse = np.mean((a.astype(np.float32) - b.astype(np.float32)) ** 2)
            if mse < 1e-10:
                return float('inf')
            return float(20 * np.log10(255.0 / np.sqrt(mse)))

        inp_gray = cv2.cvtColor(np.array(user_file.convert("RGB")), cv2.COLOR_RGB2GRAY).astype(np.float32)
        out_gray = cv2.cvtColor(cv2.imread(out_path), cv2.COLOR_BGR2GRAY).astype(np.float32)

        in_noise  = _noise_level(inp_gray)
        out_noise = _noise_level(out_gray)
        in_sharp  = _sharpness(inp_gray)
        out_sharp = _sharpness(out_gray)
        psnr_val  = _psnr(inp_gray, out_gray)
        noise_red = (in_noise - out_noise) / (in_noise + 1e-6) * 100
        sharp_chg = (out_sharp - in_sharp) / (in_sharp + 1e-6) * 100

        m1, m2, m3 = st.columns(3)
        m1.markdown(f'<div class="metric-card"><div class="metric-label">Noise Reduction</div><div class="metric-value">{noise_red:.1f}%</div></div>', unsafe_allow_html=True)
        m2.markdown(f'<div class="metric-card"><div class="metric-label">Input Noise Level</div><div class="metric-value">{in_noise:.4f}</div></div>', unsafe_allow_html=True)
        m3.markdown(f'<div class="metric-card"><div class="metric-label">Output Noise Level</div><div class="metric-value">{out_noise:.4f}</div></div>', unsafe_allow_html=True)

        st.markdown("<div style='margin-top:10px'></div>", unsafe_allow_html=True)
        m4, m5, m6 = st.columns(3)
        m4.markdown(f'<div class="metric-card"><div class="metric-label">PSNR</div><div class="metric-value">{"∞" if psnr_val == float("inf") else f"{psnr_val:.1f} dB"}</div></div>', unsafe_allow_html=True)
        m5.markdown(f'<div class="metric-card"><div class="metric-label">Input Sharpness</div><div class="metric-value">{in_sharp:.1f}</div></div>', unsafe_allow_html=True)
        m6.markdown(f'<div class="metric-card"><div class="metric-label">Sharpness Change</div><div class="metric-value">{sharp_chg:+.1f}%</div></div>', unsafe_allow_html=True)