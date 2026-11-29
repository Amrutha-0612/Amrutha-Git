"""
train_sp_model.py
Trains a color DnCNN for Salt & Pepper noise removal.
Architecture: 17-layer DnCNN, 3-channel I/O (color), residual learning.
Training pairs are generated on-the-fly: add S&P to clean patches.
"""

import os, glob
import numpy as np
from PIL import Image
import torch
import torch.nn as nn
import torch.optim as optim
import torch.nn.functional as F

BASE_DIR  = os.path.dirname(os.path.abspath(__file__))
CLEAN_DIR = os.path.join(BASE_DIR, "dataset", "clean")
MODEL_OUT = os.path.join(BASE_DIR, "model", "dncnn_sp.pth")

PATCH_SIZE    = 64
PATCHES_PER   = 500   # patches per image per epoch (more = better with few images)
BATCH_SIZE    = 16
EPOCHS        = 50
LR            = 1e-3
VAL_SPLIT     = 0.2   # 20% of images held out for validation


# ── Architecture ──────────────────────────────────────────────────────────────
class DnCNN_Color(nn.Module):
    def __init__(self, nc=64, nb=17):
        super().__init__()
        layers = [nn.Conv2d(3, nc, 3, padding=1, bias=True), nn.ReLU(inplace=True)]
        for _ in range(nb - 2):
            layers += [nn.Conv2d(nc, nc, 3, padding=1, bias=True), nn.ReLU(inplace=True)]
        layers += [nn.Conv2d(nc, 3, 3, padding=1, bias=True)]
        self.model = nn.Sequential(*layers)

    def forward(self, x):
        return x - self.model(x)   # residual: clean = noisy - predicted_noise


# ── S&P noise injection ───────────────────────────────────────────────────────
def add_sp_noise(patch, density):
    """patch: (3,H,W) float32 tensor in [0,1]. Returns noisy copy."""
    noisy = patch.clone()
    H, W  = patch.shape[1], patch.shape[2]
    total = H * W
    n_bad = int(total * density)
    if n_bad == 0:
        return noisy
    idx  = torch.randperm(total)[:n_bad]
    rows = idx // W
    cols = idx % W
    vals = torch.randint(0, 2, (n_bad,)).float()   # 0.0 (pepper) or 1.0 (salt)
    for ch in range(3):
        noisy[ch][rows, cols] = vals
    return noisy


# ── Data loading ──────────────────────────────────────────────────────────────
def load_clean_images():
    images = []
    for ext in ["*.bmp", "*.png", "*.jpg", "*.jpeg"]:
        for fpath in glob.glob(os.path.join(CLEAN_DIR, ext)):
            try:
                arr = np.array(Image.open(fpath).convert("RGB")).astype(np.float32) / 255.0
                if arr.shape[0] >= PATCH_SIZE and arr.shape[1] >= PATCH_SIZE:
                    images.append(arr)
            except Exception:
                pass
    return images


def augment(p):
    """8 deterministic augmentations: 4 rotations × 2 flips."""
    versions = []
    for k in range(4):
        r = np.rot90(p, k).copy()
        versions.append(r)
        versions.append(r[::-1].copy())
    return versions


def random_patches(images, n_per_image):
    patches = []
    for img in images:
        h, w = img.shape[:2]
        for _ in range(n_per_image):
            r = np.random.randint(0, h - PATCH_SIZE)
            c = np.random.randint(0, w - PATCH_SIZE)
            p = img[r:r+PATCH_SIZE, c:c+PATCH_SIZE]
            aug = augment(p)
            chosen = aug[np.random.randint(len(aug))]
            patches.append(torch.from_numpy(chosen.transpose(2, 0, 1).copy()))
    np.random.shuffle(patches)
    return patches


def eval_loss(model, images, device):
    """Validation loss over fixed patches with fixed noise density."""
    model.eval()
    patches = random_patches(images, 50)
    total, n = 0.0, 0
    with torch.no_grad():
        for i in range(0, len(patches) - BATCH_SIZE + 1, BATCH_SIZE):
            clean  = torch.stack(patches[i:i+BATCH_SIZE]).to(device)
            noisy  = torch.stack([add_sp_noise(p, 0.20) for p in clean])
            total += F.l1_loss(model(noisy), clean).item()
            n += 1
    model.train()
    return total / max(n, 1)


# ── Training loop ─────────────────────────────────────────────────────────────
def main():
    os.makedirs(os.path.join(BASE_DIR, "model"), exist_ok=True)

    print("Loading clean images from dataset/clean/ ...")
    images = load_clean_images()
    if not images:
        print("ERROR: No images found in dataset/clean/")
        return

    # Train / validation split
    np.random.shuffle(images)
    n_val      = max(1, int(len(images) * VAL_SPLIT))
    val_images = images[:n_val]
    trn_images = images[n_val:]
    print(f"Images: {len(trn_images)} train | {len(val_images)} val")
    print(f"Patches/epoch: {len(trn_images) * PATCHES_PER}  (x8 augmentation)")
    print(f"NOTE: add more images to dataset/clean/ for better generalisation")

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    print(f"Device: {device}")

    model     = DnCNN_Color(nc=64, nb=17).to(device)
    optimizer = optim.Adam(model.parameters(), lr=LR)
    scheduler = optim.lr_scheduler.StepLR(optimizer, step_size=15, gamma=0.5)

    best_val = float("inf")

    for epoch in range(1, EPOCHS + 1):
        model.train()
        patches        = random_patches(trn_images, PATCHES_PER)
        total_loss, nb = 0.0, 0

        for i in range(0, len(patches) - BATCH_SIZE + 1, BATCH_SIZE):
            clean   = torch.stack(patches[i:i+BATCH_SIZE]).to(device)
            density = float(np.random.uniform(0.05, 0.50))
            noisy   = torch.stack([add_sp_noise(p, density) for p in clean])

            out  = model(noisy)
            loss = F.l1_loss(out, clean)

            optimizer.zero_grad()
            loss.backward()
            nn.utils.clip_grad_norm_(model.parameters(), 0.5)
            optimizer.step()

            total_loss += loss.item()
            nb         += 1

        scheduler.step()
        trn_avg = total_loss / max(nb, 1)
        val_avg = eval_loss(model, val_images, device)

        saved = ""
        if val_avg < best_val:
            best_val = val_avg
            torch.save(model.state_dict(), MODEL_OUT)
            saved = "  [saved]"

        print(f"Epoch {epoch:3d}/{EPOCHS}  train={trn_avg:.5f}  val={val_avg:.5f}  best_val={best_val:.5f}{saved}")

    print(f"\nDone. Model saved to {MODEL_OUT}")


if __name__ == "__main__":
    main()
