// src/spectral.c
#include <stdio.h>
#include <stdlib.h>
#include <math.h>
#include <string.h>
#include "spectral.h"

#define PI 3.14159265358979323846

unsigned char clamp_to_byte(double value) {
    if (value < 0)   return 0;
    if (value > 255) return 255;
    return (unsigned char)(value + 0.5); // Added +0.5 for accurate rounding
}

void fft(Complex *arr, int n, int inverse) {
    for (int i = 1, j = 0; i < n; i++) {
        int bit = n >> 1;
        for (; j & bit; bit >>= 1) j ^= bit;
        j ^= bit;
        if (i < j) {
            Complex tmp = arr[i]; arr[i] = arr[j]; arr[j] = tmp;
        }
    }

    for (int len = 2; len <= n; len <<= 1) {
        double ang = 2.0 * PI / len * (inverse ? 1 : -1);
        Complex wlen = { cos(ang), sin(ang) };
        for (int i = 0; i < n; i += len) {
            Complex w = { 1.0, 0.0 };
            for (int j = 0; j < len / 2; j++) {
                Complex u = arr[i + j];
                Complex v = {
                    arr[i + j + len/2].real * w.real - arr[i + j + len/2].imag * w.imag,
                    arr[i + j + len/2].real * w.imag + arr[i + j + len/2].imag * w.real
                };
                arr[i + j].real          = u.real + v.real;
                arr[i + j].imag          = u.imag + v.imag;
                arr[i + j + len/2].real  = u.real - v.real;
                arr[i + j + len/2].imag  = u.imag - v.imag;
                double nw_r = w.real * wlen.real - w.imag * wlen.imag;
                double nw_i = w.real * wlen.imag + w.imag * wlen.real;
                w.real = nw_r; w.imag = nw_i;
            }
        }
    }

    if (inverse) {
        for (int i = 0; i < n; i++) {
            arr[i].real /= n;
            arr[i].imag /= n;
        }
    }
}

void compute_2d_fft(Complex **grid, int h, int w, int inverse) {
    for (int i = 0; i < h; i++)
        fft(grid[i], w, inverse);

    Complex *col = malloc(h * sizeof(Complex));
    if (!col) return;
    for (int j = 0; j < w; j++) {
        for (int i = 0; i < h; i++) col[i] = grid[i][j];
        fft(col, h, inverse);
        for (int i = 0; i < h; i++) grid[i][j] = col[i];
    }
    free(col);
}

void apply_low_pass_filter(Complex **grid, int h, int w, double cutoff_radius) {
    int order = 4; /* higher order → sharper rolloff, less passband blur */
    for (int i = 0; i < h; i++) {
        for (int j = 0; j < w; j++) {
            int fi = (i < h/2) ? i : i - h;
            int fj = (j < w/2) ? j : j - w;
            double dist = sqrt((double)(fi*fi + fj*fj));
            if (dist == 0.0) continue;
            double H = 1.0 / (1.0 + pow(dist / cutoff_radius, 2.0 * order));
            grid[i][j].real *= H;
            grid[i][j].imag *= H;
        }
    }
}

void frequencyDomainFilter(unsigned char *img, int width, int height, float cutoff) {
    int h = height;
    int w = width;

    Complex **grid = malloc(h * sizeof(Complex *));
    for (int i = 0; i < h; i++) {
        grid[i] = malloc(w * sizeof(Complex));
    }

    for (int i = 0; i < h; i++) {
        for (int j = 0; j < w; j++) {
            grid[i][j].real = (double)img[i * w + j];
            grid[i][j].imag = 0.0;
        }
    }

    compute_2d_fft(grid, h, w, 0);
    
    /* cutoff 50 suppresses broadband Gaussian noise; unsharp mask in image_healer
       restores structural sharpness after filtering */
    apply_low_pass_filter(grid, h, w, 50.0);
    
    compute_2d_fft(grid, h, w, 1);

    for (int i = 0; i < h; i++) {
        for (int j = 0; j < w; j++) {
            img[i * w + j] = clamp_to_byte(grid[i][j].real);
        }
    }

    for (int i = 0; i < h; i++) free(grid[i]);
    free(grid);
}