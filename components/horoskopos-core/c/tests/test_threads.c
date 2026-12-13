/* Concurrency: NTHREADS threads released together by a barrier hit a fresh
 * set (nothing decoded yet) with a mix of heph_position, heph_state and
 * heph_preload; every result must equal the single-threaded reference.
 * A second scenario adds a file whose body data is corrupt: every thread must
 * get HEPH_E_CORRUPT for it, consistently, with no crash or race. */
#define _POSIX_C_SOURCE 200809L
#include "heph.h"

#include <pthread.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define NTHREADS 16
#define NQ 400

/* Portable barrier (works on macOS as well as Linux) with abort support so a
 * partial pthread_create failure never deadlocks already-spawned threads. */
typedef struct {
    pthread_mutex_t mu;
    pthread_cond_t cv;
    size_t waiting, target;
    int go, aborted;
} gate_t;

static void gate_init(gate_t *g, size_t target) {
    pthread_mutex_init(&g->mu, NULL);
    pthread_cond_init(&g->cv, NULL);
    g->waiting = 0;
    g->target = target;
    g->go = 0;
    g->aborted = 0;
}

static int gate_wait(gate_t *g) {
    pthread_mutex_lock(&g->mu);
    if (++g->waiting == g->target) {
        g->go = 1;
        pthread_cond_broadcast(&g->cv);
    }
    while (!g->go && !g->aborted) pthread_cond_wait(&g->cv, &g->mu);
    int ok = !g->aborted;
    pthread_mutex_unlock(&g->mu);
    return ok;
}

static void gate_abort(gate_t *g) {
    pthread_mutex_lock(&g->mu);
    g->aborted = 1;
    pthread_cond_broadcast(&g->cv);
    pthread_mutex_unlock(&g->mu);
}

static void gate_destroy(gate_t *g) {
    pthread_cond_destroy(&g->cv);
    pthread_mutex_destroy(&g->mu);
}

static heph_set *g_set;
static gate_t g_gate;
static double g_jd[NQ], g_ref[NQ][3], g_refv[NQ][3];
static char g_body[NQ][32];   /* copies: names die with their set */
static int g_fail;
static const char *g_corrupt_body;
static double g_corrupt_jd;

static void fail(const char *why) {
    fprintf(stderr, "FAIL: %s\n", why);
    __atomic_store_n(&g_fail, 1, __ATOMIC_SEQ_CST);
}

static void *worker(void *arg) {
    size_t off = (size_t)(uintptr_t)arg;
    if (!gate_wait(&g_gate)) return NULL;
    if (off % 5 == 0 && heph_preload(g_set) != HEPH_OK && !g_corrupt_body) fail("preload");
    for (size_t k = 0; k < NQ; k++) {
        size_t i = (k + off * 37) % NQ;
        double p[3], v[3];
        if ((k + off) % 2) {
            if (heph_state(g_set, g_body[i], g_jd[i], "earth", p, v) != HEPH_OK) fail("state status");
            else if (memcmp(p, g_ref[i], sizeof p) || memcmp(v, g_refv[i], sizeof v)) fail("state differs");
        } else {
            if (heph_position(g_set, g_body[i], g_jd[i], "earth", p) != HEPH_OK) fail("position status");
            else if (memcmp(p, g_ref[i], sizeof p)) fail("position differs");
        }
        if (g_corrupt_body &&
            heph_position(g_set, g_corrupt_body, g_corrupt_jd, NULL, p) != HEPH_E_CORRUPT)
            fail("corrupt body not reported consistently");
    }
    return NULL;
}

static int open_paths(size_t n, char *const *paths, heph_set **s) {
    size_t bad = n;
    heph_status st = heph_open((const char *const *)paths, n, s, &bad);
    if (st != HEPH_OK)
        fprintf(stderr, "open %s: %s\n", paths[bad < n ? bad : 0], heph_strerror(st));
    return st == HEPH_OK;
}

static int run_round(size_t n, char *const *paths) {
    if (!open_paths(n, paths, &g_set)) { fail("open_paths"); return 0; }
    pthread_t th[NTHREADS];
    size_t created = 0;
    int ok = 1;
    gate_init(&g_gate, NTHREADS);
    for (size_t t = 0; t < NTHREADS; t++) {
        if (pthread_create(&th[t], NULL, worker, (void *)(uintptr_t)t) != 0) {
            fail("pthread_create");
            gate_abort(&g_gate);
            ok = 0;
            break;
        }
        created++;
    }
    for (size_t t = 0; t < created; t++) pthread_join(th[t], NULL);
    gate_destroy(&g_gate);
    heph_close(g_set);
    g_set = NULL;
    return ok;
}

int main(int argc, char **argv) {
    /* usage: test_threads GOOD.heph... [-- CORRUPT.heph BODY] */
    int ngood = argc - 1;
    char *corrupt = NULL;
    const char *corrupt_body = NULL;
    for (int i = 1; i < argc; i++) {
        if (!strcmp(argv[i], "--")) {
            if (i + 3 != argc) {
                fprintf(stderr, "usage: test_threads FILE... [-- CORRUPT.heph BODY]\n");
                return 2;
            }
            ngood = i - 1;
            corrupt = argv[i + 1];
            corrupt_body = argv[i + 2];
            break;
        }
    }
    if (ngood < 1) { fprintf(stderr, "usage: test_threads FILE... [-- CORRUPT.heph BODY]\n"); return 2; }
    heph_set *ref = NULL;
    if (!open_paths((size_t)ngood, argv + 1, &ref)) return 2;
    double e0, e1;
    if (heph_coverage(ref, "earth", &e0, &e1) != HEPH_OK) {
        fprintf(stderr, "need a planets file\n");
        heph_close(ref);
        return 2;
    }
    size_t nb = heph_body_count(ref);
    srand(12345);
    for (size_t i = 0; i < NQ; i++) {
        const char *b;
        double lo, hi;
        int tries = 0;
        do {
            b = heph_body_name(ref, (size_t)rand() % nb);
            if (++tries > 10000) { heph_close(ref); return 2; }
        } while (strcmp(b, "earth") == 0 || heph_coverage(ref, b, &lo, &hi) != HEPH_OK ||
                 (lo < e0 ? e0 : lo) >= (hi > e1 ? e1 : hi));
        if (lo < e0) lo = e0;
        if (hi > e1) hi = e1;
        double f = (double)rand() / RAND_MAX;
        snprintf(g_body[i], sizeof g_body[i], "%s", b);
        g_jd[i] = lo * (1.0 - f) + hi * f;
        if (heph_position(ref, b, g_jd[i], "earth", g_ref[i]) != HEPH_OK) {
            snprintf(g_body[i], sizeof g_body[i], "sun");
            g_jd[i] = 0.5 * (e0 + e1);
            if (heph_position(ref, "sun", g_jd[i], "earth", g_ref[i]) != HEPH_OK) { heph_close(ref); return 2; }
        }
        double p[3];
        if (heph_state(ref, g_body[i], g_jd[i], "earth", p, g_refv[i]) != HEPH_OK) { heph_close(ref); return 2; }
    }
    heph_close(ref);

    if (corrupt) {
        heph_set *cs = NULL;
        double clo, chi;
        if (!open_paths(1, &corrupt, &cs) || heph_coverage(cs, corrupt_body, &clo, &chi) != HEPH_OK) {
            fprintf(stderr, "corrupt file %s does not cover body %s\n", corrupt, corrupt_body);
            heph_close(cs);
            return 2;
        }
        g_corrupt_jd = 0.5 * clo + 0.5 * chi;
        heph_close(cs);
    }

    char **paths = calloc((size_t)ngood + 1, sizeof *paths);
    if (!paths) return 2;
    size_t n = (size_t)ngood;
    for (size_t i = 0; i < n; i++) paths[i] = argv[1 + i];

    g_corrupt_body = NULL;
    for (int round = 0; round < 5; round++)
        if (!run_round(n, paths)) break;
    if (!g_fail && corrupt) {
        g_corrupt_body = corrupt_body;
        paths[n++] = corrupt;
        for (int round = 0; round < 3; round++)
            if (!run_round(n, paths)) break;
    }
    free(paths);
    if (g_fail) { printf("FAIL\n"); return 1; }
    printf("threads ok: %d threads x %d mixed queries, 5 clean rounds%s\n", NTHREADS, NQ,
           corrupt ? " + 3 rounds with a corrupt file (consistent HEPH_E_CORRUPT)" : "");
    return 0;
}
