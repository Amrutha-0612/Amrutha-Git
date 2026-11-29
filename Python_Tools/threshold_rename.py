import cv2
import numpy as np
import os
from skimage.measure import shannon_entropy
from sklearn.tree import DecisionTreeClassifier, export_text

def extract_patch_features(folder_path, label_type, patch_size=16):
    features = []
    labels = [] # 0 = Clean, 1 = Salt&Pepper, 2 = Gaussian
    
    for filename in os.listdir(folder_path):
        if filename.endswith(('.jpg', '.png', '.bmp')):
            img = cv2.imread(os.path.join(folder_path, filename), cv2.IMREAD_GRAYSCALE)
            h, w = img.shape
            
            # Break image into small patches to extract local characteristics
            for y in range(0, h - patch_size, patch_size):
                for x in range(0, w - patch_size, patch_size):
                    patch = img[y:y+patch_size, x:x+patch_size]
                    
                    # Compute numerical statistical traits
                    variance = np.var(patch)
                    entropy = shannon_entropy(patch)
                    
                    features.append([variance, entropy])
                    labels.append(label_type)
    return features, labels

print("Extracting statistical features from image patches...")
f_clean, l_clean = extract_patch_features("../dataset/clean/", label_type=0)
f_sp, l_sp = extract_patch_features("../dataset/corrupted_salt_pepper/", label_type=1)
f_gauss, l_gauss = extract_patch_features("../dataset/corrupted_gaussian/", label_type=2)

# Combine datasets
X = np.array(f_clean + f_sp + f_gauss)
y = np.array(l_clean + l_sp + l_gauss)

# Train a shallow decision tree to find the clean boundary logic rules
clf = DecisionTreeClassifier(max_depth=3)
clf.fit(X, y)

print("\n=== TRAINED C-LOGIC DECISION TREE REGULATORS ===")
tree_rules = export_text(clf, feature_names=['Variance', 'Entropy'])
print(tree_rules)