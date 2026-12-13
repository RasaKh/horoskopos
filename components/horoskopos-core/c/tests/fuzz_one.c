/* Open one (possibly corrupted) file, alone and with companions, preload and
 * query every body through every API path. Must never crash or trip a
 * sanitizer; error codes are fine. */
#include "heph.h"

#include <math.h>
#include <stdio.h>

static double lerp(double lo, double hi, double f) { return lo * (1.0 - f) + hi * f; }  /* no hi-lo overflow */

static void exercise(heph_set *s) {
    const char *centers[] = {NULL, "ssb", "sun", "earth", "moon", "nonexistent"};
    double v, lo, hi, p[3], vel[3], L[8], H[8];
    size_t n;
    (void)heph_constant(s, "EMRAT", &v);
    (void)heph_constant(s, "AU", &v);
    (void)heph_preload(s);
    size_t nb = heph_body_count(s);
    for (size_t i = 0; i < nb; i++) {
        const char *b = heph_body_name(s, i);
        (void)heph_reliable_span(s, b, 1, &lo, &hi);
        (void)heph_coverage_intervals(s, b, L, H, 8, &n);
        if (heph_coverage(s, b, &lo, &hi) != HEPH_OK) continue;
        double fr[] = {0.0, 1e-9, 0.25, 0.5, 0.75, 1.0 - 1e-9, 1.0};
        for (size_t k = 0; k < sizeof fr / sizeof fr[0]; k++) {
            double jd = lerp(lo, hi, fr[k]);
            for (size_t c = 0; c < sizeof centers / sizeof centers[0]; c++) {
                (void)heph_position(s, b, jd, centers[c], p);
                (void)heph_state(s, b, jd, centers[c], p, vel);
            }
        }
        double dlo = fmax(1e-4, fabs(lo) * 1e-12);
        double dhi = fmax(1e-4, fabs(hi) * 1e-12);
        (void)heph_position(s, b, lo - dlo, "earth", p);     /* just outside */
        (void)heph_state(s, b, hi + dhi, "earth", p, vel);
        (void)heph_position(s, b, NAN, "earth", p);
        (void)heph_position(s, b, INFINITY, NULL, p);
    }
}

int main(int argc, char **argv) {
    if (argc < 2) return 2;
    for (int mode = 0; mode < 2; mode++) {
        heph_set *s = NULL;
        size_t bad;
        heph_status st = mode == 0 ? heph_open((const char *const *)&argv[1], 1, &s, &bad)
                                   : heph_open((const char *const *)&argv[1], (size_t)(argc - 1), &s, &bad);
        if (st == HEPH_OK) exercise(s);
        heph_close(s);
        printf("%d\n", (int)st);   /* line 0: mutant alone; line 1: mutant + companions */
    }
    return 0;
}
