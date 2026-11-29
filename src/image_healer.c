/* * src/image_healer.c
 * Core System Engine & File I/O Pipeline
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <math.h>
#include "analysis.h"
#include "logic.h"
#include "spectral.h"

#pragma pack(push, 1)
typedef struct {
    unsigned short type;
    unsigned int   size;
    unsigned short reserved1, reserved2;
    unsigned int   offset;
} BMPFileHeader;

typedef struct {
    unsigned int   size;
    int            width, height;
    unsigned short planes, bit_count;
    unsigned int   compression, size_image;
    int            x_pels, y_pels;
    unsigned int   clr_used, clr_important;
} BMPInfoHeader;
#pragma pack(pop)

typedef struct {
    int width, height;
    unsigned char *data; /* Flat 1D packed byte stream layout: RGBRGBRGB... */
} Image;

static Image *load_bmp(const char *path) {
    FILE *f = fopen(path, "rb");
    if (!f) { fprintf(stderr, "Cannot open file path: %s\n", path); return NULL; }

    BMPFileHeader fh;
    BMPInfoHeader ih;
    fread(&fh, sizeof(fh), 1, f);
    fread(&ih, sizeof(ih), 1, f);

    if (fh.type != 0x4D42 || ih.bit_count != 24) {
        fprintf(stderr, "Only uncompressed 24-bit BMP layouts supported.\n");
        fclose(f); return NULL;
    }

    int W = ih.width, H = abs(ih.height);
    int row_size = (W * 3 + 3) & ~3; 
    unsigned char *raw = malloc(row_size * H);
    fseek(f, fh.offset, SEEK_SET);
    fread(raw, row_size, H, f);
    fclose(f);

    Image *img = malloc(sizeof(Image));
    img->width = W; img->height = H;
    img->data  = malloc(W * H * 3);

    int flip = (ih.height > 0); 
    for (int r = 0; r < H; r++) {
        int src_row = flip ? (H - 1 - r) : r;
        for (int c = 0; c < W; c++) {
            unsigned char *src = raw + src_row * row_size + c * 3;
            unsigned char *dst = img->data + (r * W + c) * 3;
            dst[0] = src[2]; /* Red */
            dst[1] = src[1]; /* Green */
            dst[2] = src[0]; /* Blue */
        }
    }
    free(raw);
    return img;
}

static int save_bmp(const char *path, Image *img) {
    int W = img->width, H = img->height;
    int row_size = (W * 3 + 3) & ~3;
    int data_size = row_size * H;

    BMPFileHeader fh;
    BMPInfoHeader ih;
    memset(&fh, 0, sizeof(fh));
    memset(&ih, 0, sizeof(ih));

    fh.type     = 0x4D42;
    fh.size     = sizeof(fh) + sizeof(ih) + data_size;
    fh.offset   = sizeof(fh) + sizeof(ih);
    ih.size     = sizeof(ih);
    ih.width    = W;
    ih.height   = -H; 
    ih.planes   = 1;
    ih.bit_count= 24;
    ih.size_image = data_size;

    FILE *f = fopen(path, "wb");
    if (!f) { fprintf(stderr, "Cannot write output file stream to %s\n", path); return -1; }
    fwrite(&fh, sizeof(fh), 1, f);
    fwrite(&ih, sizeof(ih), 1, f);

    unsigned char *row = calloc(row_size, 1);
    for (int r = 0; r < H; r++) {
        for (int c = 0; c < W; c++) {
            unsigned char *src = img->data + (r * W + c) * 3;
            row[c*3+0] = src[2]; /* Blue */
            row[c*3+1] = src[1]; /* Green */
            row[c*3+2] = src[0]; /* Red */
        }
        fwrite(row, row_size, 1, f);
    }
    free(row);
    fclose(f);
    return 0;
}

static unsigned char clamp_uc(float v) {
    if (v < 0.0f)   return 0;
    if (v > 255.0f) return 255;
    return (unsigned char)(v + 0.5f);
}

/* Unsharp mask: output = src + amount * (src - gaussian_blur(src))
   Restores perceived sharpness after noise-removal blurring. */
static void unsharp_mask(Image *img, float amount) {
    int W = img->width, H = img->height;
    float *blur  = malloc(W * H * sizeof(float));
    unsigned char *out = malloc(W * H * 3);
    if (!blur || !out) { free(blur); free(out); return; }
    memcpy(out, img->data, W * H * 3);

    for (int ch = 0; ch < 3; ch++) {
        /* 3×3 Gaussian: [1 2 1 / 2 4 2 / 1 2 1] / 16 */
        for (int r = 1; r < H - 1; r++) {
            for (int c = 1; c < W - 1; c++) {
                float v =
                    1*img->data[((r-1)*W+(c-1))*3+ch] + 2*img->data[((r-1)*W+c)*3+ch] + 1*img->data[((r-1)*W+(c+1))*3+ch] +
                    2*img->data[(r*W+(c-1))*3+ch]     + 4*img->data[(r*W+c)*3+ch]     + 2*img->data[(r*W+(c+1))*3+ch] +
                    1*img->data[((r+1)*W+(c-1))*3+ch] + 2*img->data[((r+1)*W+c)*3+ch] + 1*img->data[((r+1)*W+(c+1))*3+ch];
                blur[r*W+c] = v / 16.0f;
            }
        }
        /* output = original + amount * (original - blurred) */
        for (int r = 1; r < H - 1; r++) {
            for (int c = 1; c < W - 1; c++) {
                float orig = img->data[(r*W+c)*3+ch];
                out[(r*W+c)*3+ch] = clamp_uc(orig + amount * (orig - blur[r*W+c]));
            }
        }
    }
    memcpy(img->data, out, W * H * 3);
    free(blur);
    free(out);
}

/* 5×5 Gaussian blur — σ≈1.4 per pass, 5 passes ≈ σ_total~3.1 */
static void gaussian_blur_5x5(Image *img) {
    static const int K[5][5] = {
        { 1,  4,  6,  4,  1},
        { 4, 16, 24, 16,  4},
        { 6, 24, 36, 24,  6},
        { 4, 16, 24, 16,  4},
        { 1,  4,  6,  4,  1}
    };
    int W = img->width, H = img->height;
    unsigned char *out = malloc(W * H * 3);
    memcpy(out, img->data, W * H * 3);
    for (int r = 2; r < H - 2; r++) {
        for (int c = 2; c < W - 2; c++) {
            for (int ch = 0; ch < 3; ch++) {
                int sum = 0;
                for (int dr = -2; dr <= 2; dr++)
                    for (int dc = -2; dc <= 2; dc++)
                        sum += K[dr+2][dc+2] * img->data[((r+dr)*W+(c+dc))*3+ch];
                out[(r*W+c)*3+ch] = (unsigned char)(sum / 256);
            }
        }
    }
    memcpy(img->data, out, W * H * 3);
    free(out);
}

/* ── Bilateral Filter ────────────────────────────────────────────────────────
   Weights each neighbour by spatial closeness AND intensity similarity.
   Flat noisy regions → heavily averaged (noise gone).
   Edges → neighbour across edge gets near-zero weight (edge preserved).
   sigma_s : spatial spread  (controls window reach)
   sigma_r : range/intensity spread (controls how strict the edge guard is)  */
static void bilateral_filter(Image *img, float sigma_s, float sigma_r) {
    int W = img->width, H = img->height;
    int radius = (int)(sigma_s * 1.5f + 0.5f);
    if (radius < 2) radius = 2;
    if (radius > 6) radius = 6;

    float two_ss = 2.0f * sigma_s * sigma_s;
    float two_sr = 2.0f * sigma_r * sigma_r;

    /* Precompute spatial weights (constant for every pixel) */
    int diam = 2 * radius + 1;
    float *ws = malloc(diam * diam * sizeof(float));
    for (int dr = -radius; dr <= radius; dr++)
        for (int dc = -radius; dc <= radius; dc++)
            ws[(dr+radius)*diam+(dc+radius)] =
                expf(-(float)(dr*dr + dc*dc) / two_ss);

    unsigned char *out = malloc(W * H * 3);
    memcpy(out, img->data, W * H * 3);

    for (int r = radius; r < H - radius; r++) {
        for (int c = radius; c < W - radius; c++) {
            for (int ch = 0; ch < 3; ch++) {
                float center  = (float)img->data[(r*W+c)*3+ch];
                float sum_val = 0.0f, sum_w = 0.0f;

                for (int dr = -radius; dr <= radius; dr++) {
                    for (int dc = -radius; dc <= radius; dc++) {
                        float nbr  = (float)img->data[((r+dr)*W+(c+dc))*3+ch];
                        float diff = center - nbr;
                        float w    = ws[(dr+radius)*diam+(dc+radius)]
                                     * expf(-(diff*diff) / two_sr);
                        sum_val += w * nbr;
                        sum_w   += w;
                    }
                }
                out[(r*W+c)*3+ch] = clamp_uc(sum_val / sum_w);
            }
        }
    }
    memcpy(img->data, out, W * H * 3);
    free(out);
    free(ws);
}

static void sort3(unsigned char *a) {
    for (int i = 1; i < 9; i++) {
        unsigned char key = a[i]; int j = i - 1;
        while (j >= 0 && a[j] > key) { a[j+1] = a[j]; j--; }
        a[j+1] = key;
    }
}

void medianFilter(Image *img) {
    int W = img->width, H = img->height;
    unsigned char *out = malloc(W * H * 3);
    memcpy(out, img->data, W * H * 3);

    for (int r = 1; r < H - 1; r++) {
        for (int c = 1; c < W - 1; c++) {
            for (int ch = 0; ch < 3; ch++) {
                unsigned char window[9];
                int k = 0;
                for (int dr = -1; dr <= 1; dr++)
                    for (int dc = -1; dc <= 1; dc++)
                        window[k++] = img->data[((r+dr)*W+(c+dc))*3+ch];
                sort3(window);
                out[(r*W+c)*3+ch] = window[4];
            }
        }
    }
    memcpy(img->data, out, W * H * 3);
    free(out);
}

/* ── STAGE 2A: Laplacian Sharpening ─────────────────────────────────────────
   Uses 8-connected Laplacian kernel to detect edges, then adds them back.
   output = input + strength * laplacian(input)
   Brings back contours and fine structure lost during blurring.           */
static void laplacian_sharpen(Image *img, float strength) {
    int W = img->width, H = img->height;
    unsigned char *out = malloc(W * H * 3);
    memcpy(out, img->data, W * H * 3);

    for (int r = 1; r < H - 1; r++) {
        for (int c = 1; c < W - 1; c++) {
            for (int ch = 0; ch < 3; ch++) {
                int ctr = img->data[(r*W+c)*3+ch];
                int lap =
                    -img->data[((r-1)*W+(c-1))*3+ch] - img->data[((r-1)*W+c)*3+ch] - img->data[((r-1)*W+(c+1))*3+ch]
                    -img->data[(r*W+(c-1))*3+ch]      + 8*ctr                        - img->data[(r*W+(c+1))*3+ch]
                    -img->data[((r+1)*W+(c-1))*3+ch] - img->data[((r+1)*W+c)*3+ch] - img->data[((r+1)*W+(c+1))*3+ch];
                out[(r*W+c)*3+ch] = clamp_uc((float)ctr + strength * (float)lap);
            }
        }
    }
    memcpy(img->data, out, W * H * 3);
    free(out);
}

/* ── STAGE 2B: Adaptive Contrast Stretch ────────────────────────────────────
   Per-channel percentile stretch (2nd–98th percentile → 0–255).
   Expands dynamic range without blowing out highlights or crushing shadows.
   Applied after sharpening so it lifts the full clarified image.          */
static void adaptive_contrast_stretch(Image *img) {
    int W = img->width, H = img->height;
    int N = W * H;

    for (int ch = 0; ch < 3; ch++) {
        int hist[256] = {0};
        for (int i = 0; i < N; i++)
            hist[img->data[i*3+ch]]++;

        int low = 0, high = 255, cum = 0;
        for (int v = 0; v < 256; v++) {
            cum += hist[v];
            if (cum >= (int)(N * 0.02f)) { low = v; break; }
        }
        cum = 0;
        for (int v = 255; v >= 0; v--) {
            cum += hist[v];
            if (cum >= (int)(N * 0.02f)) { high = v; break; }
        }
        if (high <= low) continue;

        float scale = 255.0f / (float)(high - low);
        for (int i = 0; i < N; i++) {
            float stretched = ((float)img->data[i*3+ch] - low) * scale;
            img->data[i*3+ch] = clamp_uc(stretched);
        }
    }
}

static void extract_green_patch(Image *img, unsigned char *patch, int patch_size) {
    int cx = img->width / 2  - patch_size / 2;
    int cy = img->height / 2 - patch_size / 2;
    for (int r = 0; r < patch_size; r++)
        for (int c = 0; c < patch_size; c++)
            patch[r*patch_size+c] = img->data[((cy+r)*img->width+(cx+c))*3+1];
}

int main(int argc, char *argv[]) {
    if (argc < 3) {
        fprintf(stderr, "Usage: %s <input.bmp> <output.bmp> [class]\n", argv[0]);
        return 1;
    }

    Image *img = load_bmp(argv[1]);
    if (!img) return 1;

    int noise_class = 0;
    if (argc >= 4) {
        noise_class = atoi(argv[3]);
    } else {
        unsigned char patch[256];
        extract_green_patch(img, patch, 16);
        float var = calculate_patch_variance(patch, 256);
        float ent = calculate_patch_entropy(patch, 256);
        noise_class = classify_patch_noise(var, ent);
    }

    printf("AI Classification Diagnostic Output: Class %d\n", noise_class);

    /* ══ STAGE 1: NOISE REMOVAL ════════════════════════════════════════════ */
    if (noise_class == 1) {
        printf("[STAGE 1] Salt & Pepper — Median Filter x2 (removes impulse spikes)...\n");
        medianFilter(img);
        medianFilter(img);

    } else if (noise_class == 2) {
        printf("[STAGE 1] Gaussian — 5x5 Gaussian Blur x5 passes (noise removal)...\n");
        gaussian_blur_5x5(img);
        gaussian_blur_5x5(img);
        gaussian_blur_5x5(img);
        gaussian_blur_5x5(img);
        gaussian_blur_5x5(img);

    } else {
        printf("[STAGE 1] Clean image — noise removal bypassed.\n");
    }

    /* ══ STAGE 2: CLARITY ENHANCEMENT ══════════════════════════════════════ */
    if (noise_class != 0) {
        printf("[STAGE 2A] Laplacian Sharpening — restoring edges cleanly...\n");
        laplacian_sharpen(img, 1.50f);

        printf("[STAGE 2B] Adaptive Contrast Stretch — bringing out detail...\n");
        adaptive_contrast_stretch(img);
    }

    if (save_bmp(argv[2], img) != 0) { free(img->data); free(img); return 1; }
    printf("Restored file successfully generated.\n");

    free(img->data);
    free(img);
    return 0;
}