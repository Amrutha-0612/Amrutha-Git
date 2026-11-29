import cv2
import numpy as np
import os
import random

# Ensure output directories exist
os.makedirs("../dataset/corrupted_salt_pepper", exist_ok=True)
os.makedirs("../dataset/corrupted_gaussian", exist_ok=True)

def add_salt_and_pepper_noise(image, salt_prob, pepper_prob):
    noisy_image = image.copy()
    total_pixels = image.shape[0] * image.shape[1]
    
    # Add Salt (White pixels)
    num_salt = int(total_pixels * salt_prob)
    for _ in range(num_salt):
        y = random.randint(0, image.shape[0] - 1)
        x = random.randint(0, image.shape[1] - 1)
        noisy_image[y, x] = 255 if len(image.shape) == 2 else [255, 255, 255]
        
    # Add Pepper (Black pixels)
    num_pepper = int(total_pixels * pepper_prob)
    for _ in range(num_pepper):
        y = random.randint(0, image.shape[0] - 1)
        x = random.randint(0, image.shape[1] - 1)
        noisy_image[y, x] = 0 if len(image.shape) == 2 else [0, 0, 0]
        
    return noisy_image

def add_gaussian_noise(image, mean=0, sigma=25):
    # Generate Gaussian noise array matching image shape
    noise = np.random.normal(mean, sigma, image.shape).astype(np.float32)
    noisy_image = image.astype(np.float32) + noise
    # Clip values to stay within valid 0-255 image boundary
    noisy_image = np.clip(noisy_image, 0, 255).astype(np.uint8)
    return noisy_image

# Process all images in the clean folder
clean_dir = "../dataset/clean/"
if not os.path.exists(clean_dir) or len(os.listdir(clean_dir)) == 0:
    print(f"Please drop a few clean images into {os.path.exists(clean_dir)}")
else:
    for filename in os.listdir(clean_dir):
        if filename.endswith(('.jpg', '.png', '.bmp')):
            img_path = os.path.join(clean_dir, filename)
            img = cv2.imread(img_path)
            
            # 1. Generate and save Salt & Pepper variant
            sp_img = add_salt_and_pepper_noise(img, salt_prob=0.05, pepper_prob=0.05)
            cv2.imwrite(f"../dataset/corrupted_salt_pepper/sp_{filename}", sp_img)
            
            # 2. Generate and save Gaussian variant
            gauss_img = add_gaussian_noise(img, mean=0, sigma=30)
            cv2.imwrite(f"../dataset/corrupted_gaussian/gauss_{filename}", gauss_img)

    print("Dataset generation complete! Check your folders.")