// src/main.c
#include <stdio.h>    // Fixes the printf warning
#include <stdlib.h>
#include "analysis.h" // Fixes the calculate function warnings
#include "logic.h"    // Fixes the classify function warning

int main() {
    printf("=== Starting C Backend Diagnostic Verification ===\n");

    // Simulate a 16x16 pixel patch (Size = 256 pixels)
    unsigned char test_patch[256];

    // SCENARIO A: Simulate a flat, clean grey patch (Low variance, low entropy)
    for(int i = 0; i < 256; i++) {
        test_patch[i] = 128; 
    }
    
    float var_clean = calculate_patch_variance(test_patch, 16);
    float ent_clean = calculate_patch_entropy(test_patch, 16);
    int diagnosis_clean = classify_patch_noise(var_clean, ent_clean);
    
    printf("Clean Patch -> Var: %.2f, Ent: %.2f | Diagnosis Class: %d (Expected: 0)\n", 
            var_clean, ent_clean, diagnosis_clean);

    // SCENARIO B: Simulate Salt & Pepper Noise (Inject extreme white/black spikes)
    for(int i = 0; i < 256; i++) {
        if (i % 10 == 0) test_patch[i] = 255;      // White salt spike
        else if (i % 15 == 0) test_patch[i] = 0;   // Black pepper spike
        else test_patch[i] = 128;
    }

    float var_sp = calculate_patch_variance(test_patch, 16);
    float ent_sp = calculate_patch_entropy(test_patch, 16);
    int diagnosis_sp = classify_patch_noise(var_sp, ent_sp);

    printf("Noise Patch -> Var: %.2f, Ent: %.2f | Diagnosis Class: %d (Expected: 1)\n", 
            var_sp, ent_sp, diagnosis_sp);

    return 0;
}