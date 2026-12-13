#define _POSIX_C_SOURCE 200809L
#include "heph.h"
#include <math.h>
#include <stdio.h>
#include <time.h>

static double now(void) {
    struct timespec t;
    clock_gettime(CLOCK_MONOTONIC, &t);
    return (double)t.tv_sec + 1e-9 * (double)t.tv_nsec;
}

static int common_span(const heph_set *s, const char *body, double *out_lo, double *out_hi) {
    double bL[64], bH[64], eL[64], eH[64];
    size_t nb = 0, ne = 0;
    if (heph_coverage_intervals(s, body, bL, bH, 64, &nb) != HEPH_OK) return 0;
    if (heph_coverage_intervals(s, "earth", eL, eH, 64, &ne) != HEPH_OK) return 0;
    if (nb > 64) nb = 64;
    if (ne > 64) ne = 64;
    for (size_t i = 0; i < nb; i++)
        for (size_t k = 0; k < ne; k++) {
            double lo = fmax(bL[i], eL[k]), hi = fmin(bH[i], eH[k]);
            if (lo < hi) { *out_lo = lo; *out_hi = hi; return 1; }
        }
    return 0;
}

int main(int argc, char **argv) {
    heph_set *s = NULL;
    double p[3], acc = 0.0, t;
    char bad[512];
    int total_errs = 0;
    if (argc < 2) return 2;
    t = now();
    heph_status st = heph_open_dir(argv[1], &s, bad, sizeof bad);
    if (st != HEPH_OK) { fprintf(stderr, "open: %s (%s)\n", heph_strerror(st), bad); return 2; }
    printf("open (headers only):     %.3f s\n", now() - t);
    t = now();
    if ((st = heph_preload(s)) != HEPH_OK) {
        fprintf(stderr, "preload: %s\n", heph_strerror(st));
        heph_close(s);
        return 2;
    }
    printf("preload (decode bodies): %.3f s\n", now() - t);
    const char *b[] = {"moon", "mars", "mercury", "jupiter", "ceres", "chiron"};
    for (int k = 0; k < 6; k++) {
        double lo, hi;
        if (!common_span(s, b[k], &lo, &hi)) { printf("%-8s not loaded, skipped\n", b[k]); continue; }
        double span = hi - lo;
        if (span > 36525.0) {
            double c = 2451545.0;
            if (c - 18262.5 >= lo && c + 18262.5 <= hi) { lo = c - 18262.5; span = 36525.0; }
            else span = 36525.0;
        }
        int n = 1000000, errs = 0;
        t = now();
        for (int i = 0; i < n; i++) {
            double jd = lo + span * ((double)(i % 100000) / 100000.0);
            if (heph_position(s, b[k], jd, "earth", p) != HEPH_OK) { errs++; continue; }
            acc += p[0];
        }
        total_errs += errs;
        printf("%-8s geocentric: %.2f us/call%s\n", b[k], (now() - t) / n * 1e6,
               errs ? " (with errors!)" : "");
    }
    heph_close(s);
    if (total_errs > 0) return 1;
    return acc == 0.12345;
}
