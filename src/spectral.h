// src/spectral.h
#ifndef SPECTRAL_H
#define SPECTRAL_H

typedef struct {
    double real;
    double imag;
} Complex;

void fft(Complex *arr, int n, int inverse);
void compute_2d_fft(Complex **grid, int h, int w, int inverse);
void apply_low_pass_filter(Complex **grid, int h, int w, double cutoff_radius);

// Signature synced to process raw 1D uncompressed character streams
void frequencyDomainFilter(unsigned char *img, int width, int height, float cutoff);

#endif