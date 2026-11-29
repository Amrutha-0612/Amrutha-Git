import os
import cv2
import numpy as np
from sklearn.datasets import fetch_openml

# Absolute path configurations
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
OUTPUT_DIR = os.path.abspath(os.path.join(SCRIPT_DIR, "../dataset/clean/"))
os.makedirs(OUTPUT_DIR, exist_ok=True)

print("Fetching MNIST dataset directly from online archive (this may take a minute)...")
# fetch_openml downloads the dataset automatically
mnist = fetch_openml('mnist_784', version=1, as_frame=False, parser='auto')
images = mnist.data

print(f"Converting and saving 30 sample images to .bmp format in: {OUTPUT_DIR}")

# Process the first 30 images
for i in range(30):
    # MNIST images are flat arrays of 784 pixels (28x28)
    raw_img = images[i].reshape(28, 28).astype(np.uint8)
    
    # Upscale to 128x128 so your 16x16 pixel analysis patches fit perfectly
    resized_img = cv2.resize(raw_img, (128, 128), interpolation=cv2.INTER_NEAREST)
    
    # Save natively as an uncompressed grayscale BMP file
    file_path = os.path.join(OUTPUT_DIR, f"sample_{i+1:02d}.bmp")
    cv2.imwrite(file_path, resized_img)

print("\nSuccess! 30 pristine .bmp images are now sitting in your dataset/clean folder.")