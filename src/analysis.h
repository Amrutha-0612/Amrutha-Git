// src/analysis.h
#ifndef ANALYSIS_H
#define ANALYSIS_H

float calculate_patch_variance(unsigned char *patch, int size);
float calculate_patch_entropy(unsigned char *patch, int size);

#endif // ANALYSIS_H