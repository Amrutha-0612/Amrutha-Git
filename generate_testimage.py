import cv2
import numpy as np
import os

# Create directory if it doesn't exist
os.makedirs("test_images", exist_ok=True)

# 1. Base Image: Clean 256x256 gray square
base_img = np.ones((256, 256, 3), dtype=np.uint8) * 128

# ---- GENERATE SALT & PEPPER IMAGE ----
sp_img = base_img.copy()
# Add White Salt (random pixels set to 255)
salt_mask = np.random.rand(256, 256) < 0.05
sp_img[salt_mask] = [255, 255, 255]
# Add Black Pepper (random pixels set to 0)
pepper_mask = np.random.rand(256, 256) < 0.05
sp_img[pepper_mask] = [0, 0, 0]

cv2.imwrite("test_images/salt_and_pepper_test.bmp", sp_img)

# ---- GENERATE GAUSSIAN IMAGE ----
gauss_noise = np.random.normal(0, 30, (256, 256, 3)).astype(np.int16)
gaussian_img = np.clip(base_img.astype(np.int16) + gauss_noise, 0, 255).astype(np.uint8)

cv2.imwrite("test_images/gaussian_test.bmp", gaussian_img)

print("Success! Created 'salt_and_pepper_test.bmp' and 'gaussian_test.bmp' inside 'test_images/' folder.")