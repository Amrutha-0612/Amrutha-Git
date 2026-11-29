// src/analysis.c
#include <stdio.h>
#include <stdlib.h>
#include <math.h>
#include "analysis.h"

// Calculates Shannon Entropy of a 16x16 intensity sample patch
float calculate_patch_entropy(unsigned char *patch, int size) {
    int count[256] = {0};
    float entropy = 0.0f;

    for (int i = 0; i < size; i++)
        count[patch[i]]++;

    for (int i = 0; i < 256; i++) {
        if (count[i] > 0) {
            float p = (float)count[i] / size;
            entropy -= p * (logf(p) / logf(2.0f));
        }
    }
    return entropy;
}

float calculate_patch_variance(unsigned char *patch, int size) {
    float sum = 0.0f, mean = 0.0f, variance = 0.0f;

    for (int i = 0; i < size; i++) sum += patch[i];
    mean = sum / size;

    for (int i = 0; i < size; i++)
        variance += (patch[i] - mean) * (patch[i] - mean);

    return variance / size;
}