"""
dncnn_inference.py
DnCNN model definitions + inference helpers.
  DnCNN       — grayscale, matches KAIR dncnn_25.pth (Gaussian denoiser)
  DnCNN_Color — 3-channel color, trained by train_sp_model.py (S&P denoiser)
"""

import torch
import torch.nn as nn
import numpy as np
import cv2

# ── Grayscale DnCNN (Gaussian, matches KAIR dncnn_25.pth) ────────────────────
class DnCNN(nn.Module):
    def __init__(self, in_nc=1, out_nc=1, nc=64, nb=17):
        super(DnCNN, self).__init__()
        layers = []
        # Layer 0: Conv + ReLU
        layers += [nn.Conv2d(in_nc, nc, kernel_size=3, padding=1, bias=True),
                   nn.ReLU(inplace=True)]
        # Layers 1–15: Conv + ReLU (no BN — matches dncnn_25.pth exactly)
        for _ in range(nb - 2):
            layers += [nn.Conv2d(nc, nc, kernel_size=3, padding=1, bias=True),
                       nn.ReLU(inplace=True)]
        # Final layer: Conv only — predicts the noise residual
        layers += [nn.Conv2d(nc, out_nc, kernel_size=3, padding=1, bias=True)]
        self.model = nn.Sequential(*layers)

    def forward(self, x):
        return x - self.model(x)   # clean = noisy − predicted_noise

# ── Singleton model cache (load once, reuse across uploads) ──────────────────
_model = None

def _get_model(model_path):
    global _model
    if _model is None:
        net = DnCNN(in_nc=1, out_nc=1, nc=64, nb=17)
        state = torch.load(model_path, map_location="cpu")
        net.load_state_dict(state, strict=True)
        net.eval()
        _model = net
    return _model


def denoise_gaussian(img_bgr: np.ndarray, model_path: str) -> np.ndarray:
    """
    Denoise a Gaussian-noisy BGR image using DnCNN.

    Parameters
    ----------
    img_bgr   : uint8 numpy array (H, W, 3) in BGR order (from cv2.imread)
    model_path: path to dncnn_25.pth

    Returns
    -------
    uint8 numpy array (H, W, 3) BGR — clean image
    """
    model = _get_model(model_path)
    clean_channels = []

    for ch in range(3):
        # Normalize channel to [0, 1]
        channel = img_bgr[:, :, ch].astype(np.float32) / 255.0
        tensor  = torch.from_numpy(channel).unsqueeze(0).unsqueeze(0)  # (1,1,H,W)

        with torch.no_grad():
            out = model(tensor)

        # Clamp and scale back to uint8
        clean = np.clip(out.squeeze().numpy() * 255.0, 0, 255).astype(np.uint8)
        clean_channels.append(clean)

    return cv2.merge(clean_channels)   # back to (H, W, 3) BGR


# ── Color DnCNN (S&P denoiser, trained by train_sp_model.py) ─────────────────
class DnCNN_Color(nn.Module):
    def __init__(self, nc=64, nb=17):
        super().__init__()
        layers = [nn.Conv2d(3, nc, 3, padding=1, bias=True), nn.ReLU(inplace=True)]
        for _ in range(nb - 2):
            layers += [nn.Conv2d(nc, nc, 3, padding=1, bias=True), nn.ReLU(inplace=True)]
        layers += [nn.Conv2d(nc, 3, 3, padding=1, bias=True)]
        self.model = nn.Sequential(*layers)

    def forward(self, x):
        return x - self.model(x)


_model_sp = None

def _get_sp_model(model_path):
    global _model_sp
    if _model_sp is None:
        net = DnCNN_Color(nc=64, nb=17)
        state = torch.load(model_path, map_location="cpu")
        net.load_state_dict(state, strict=True)
        net.eval()
        _model_sp = net
    return _model_sp


def denoise_sp(img_bgr: np.ndarray, model_path: str) -> np.ndarray:
    """
    Denoise a Salt & Pepper noisy BGR image using the trained color DnCNN.
    Processes the full image in one pass (no patch tiling needed for typical sizes).
    """
    model = _get_sp_model(model_path)

    # BGR -> RGB -> (3,H,W) float [0,1]
    rgb   = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2RGB).astype(np.float32) / 255.0
    tensor = torch.from_numpy(rgb.transpose(2, 0, 1)).unsqueeze(0)   # (1,3,H,W)

    with torch.no_grad():
        out = model(tensor)

    out_np = np.clip(out.squeeze(0).numpy().transpose(1, 2, 0) * 255.0, 0, 255).astype(np.uint8)
    return cv2.cvtColor(out_np, cv2.COLOR_RGB2BGR)
