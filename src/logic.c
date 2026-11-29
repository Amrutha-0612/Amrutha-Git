// src/logic.c
#include "logic.h"

int classify_patch_noise(float variance, float entropy) {
    // Synchronized precisely with the updated tree validation constraints
    if (entropy <= 4.25f) {
        if (variance <= 1150.31f) {
            return 0; // Class 0: Clean Image
        } else {
            return 1; // Class 1: Salt & Pepper Noise
        }
    } else {
        return 2; // Class 2: Gaussian Distortion Grain
    }
}