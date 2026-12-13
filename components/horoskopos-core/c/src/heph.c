/* SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
 *
 * heph.c — reader for Horoskopos .heph files. See include/heph.h.
 *
 * Safety rules followed throughout:
 *  - every count/size read from a file is range-checked before use, all size
 *    arithmetic goes through overflow-checked helpers, and no body may
 *    decode to more than MAX_BODY_BYTES (no decompression bombs / OOM);
 *  - every byte range is checked against the actual file length, and each
 *    body's declared coverage must lie inside its Chebyshev slices;
 *  - each function that acquires resources releases them on a single
 *    cleanup path (goto out), on success and on every error;
 *  - decoded coefficient arrays are published once (release store, under
 *    the file mutex) and never modified or freed until heph_close(); readers
 *    load them with acquire semantics and take no lock;
 *  - compressed data is CRC-32 verified before decompression, its
 *    decompressed length is checked exactly, the integer stream must be
 *    consumed exactly, and every decoded value and result must be finite;
 *  - JSON numbers are checked against the JSON grammar and converted in the
 *    "C" locale (per-thread uselocale), whatever locale the host program uses;
 *  - no recursion on untrusted data (JSON subtrees are skipped iteratively;
 *    frame resolution has a fixed depth limit).
 */
#define _POSIX_C_SOURCE 200809L
#define _FILE_OFFSET_BITS 64

#include "heph.h"

#include <dirent.h>
#include <errno.h>
#include <float.h>
#include <fcntl.h>
#include <limits.h>
#include <locale.h>
#include <lzma.h>
#include <math.h>
#include <pthread.h>
#include <stdatomic.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <sys/types.h>
#include <unistd.h>

/* jsmn mixes int/unsigned positions; safe here because headers are capped
 * at MAX_HEADER_BYTES (64 MiB) < INT_MAX. Silence only for this include. */
#define JSMN_STATIC
#define JSMN_STRICT
#if defined(__GNUC__)
#pragma GCC diagnostic push
#pragma GCC diagnostic ignored "-Wsign-conversion"
#pragma GCC diagnostic ignored "-Wconversion"
#endif
#include "../third_party/jsmn.h"
#if defined(__GNUC__)
#pragma GCC diagnostic pop
#endif

/* ---- limits (shared with the Python reader, _heph.py) -------------------- */
#define MAX_HEADER_BYTES      (64u * 1024u * 1024u)
#define MAX_BODIES_PER_FILE   4096
#define MAX_CHUNKS_PER_BODY   4096
#define MAX_SEGMENTS_PER_FILE 16384
#define MAX_DEGREE            255
#define MAX_SLICES          1000000000LL
#define MAX_BODY_BYTES      ((size_t)512u * 1024u * 1024u)
#define NAME_MAX_LEN        31
#define MAX_CONSTANTS       32
#define MAX_CONSTANT_NAME   15     /* bytes */
#define MAX_KEY_BYTES       256
#define MAX_NUMBER_CHARS    63
#define MAX_FRAME_DEPTH     4
#define VEL_STEP_DAYS       1e-3
#define X_TOL               1e-7   /* rounding allowance at slice edges */
#define MAX_ANCHOR_SLIP     0.5    /* max 2*|jd - anchor|/L outside [-1, 1] */
#define TWO_PI              6.283185307179586476925286766559

typedef enum { FR_SSB, FR_GEO, FR_HELIO, FR_ELEM } frame_t;

typedef struct {
    char name[NAME_MAX_LEN + 1];
    long long id;
    frame_t frame;
    int nchan, n;
    double L, q;
    long long i0, nslices;
    int delta;
    uint64_t offset, nbytes;
    int has_crc, has_raw_len;
    uint32_t crc32;
    uint64_t raw_len;
    double mu, t0, L0, nmot, scale[6];
    double span_lo, span_hi;               /* effective segment coverage   */
    double parent_lo, parent_width;        /* parent body span (for routing) */
    int has_precise, has_usable;
    int counted;                           /* reachable: counts in file->pending */
    double precise_lo, precise_hi, usable_lo, usable_hi;
    /* Keep _Atomic fields last so metadata can be copied via offsetof(body_t, coef). */
    _Atomic(double *) coef;                /* (nslices, nchan, n+1)        */
    atomic_int sticky;                     /* HEPH_E_CORRUPT/FORMAT once bad */
} body_t;

typedef struct {
    char key[MAX_CONSTANT_NAME + 1];
    double value;
} constant_t;

typedef struct {
    char *path;
    int fd;
    uint64_t data0, file_size;
    double grid0, span_lo, span_hi;
    constant_t consts[MAX_CONSTANTS];
    size_t nconsts;
    body_t *bodies;
    size_t nbodies;
    size_t pending;          /* reachable bodies not yet decoded (under lock) */
    pthread_mutex_t lock;
    int lock_init;
} file_t;

typedef struct {
    double lo, hi;
    double parent_lo, parent_width;
    size_t file_idx;
    file_t *file;
    body_t *body;
    int reachable;           /* not entirely shadowed by earlier routes     */
} route_t;

typedef struct {
    const char *name;        /* points into a body_t name (stable)          */
    route_t *routes;
    size_t nroutes, cap;
} group_t;

struct heph_set {
    file_t *files;
    size_t nfiles;
    group_t *groups;
    size_t ngroups, gcap;
    int has_emrat;
    double emrat;
    int has_earth;           /* emb and moon both present and EMRAT known   */
};

/* ---- small checked helpers -------------------------------------------- */
static int mul_size(size_t a, size_t b, size_t *out) {
    if (a != 0 && b > SIZE_MAX / a) return 0;
    *out = a * b;
    return 1;
}

static int add_u64(uint64_t a, uint64_t b, uint64_t *out) {
    if (b > UINT64_MAX - a) return 0;
    *out = a + b;
    return 1;
}

static char *xstrdup(const char *s) {
    size_t n = strlen(s);
    char *p = malloc(n + 1);
    if (p) memcpy(p, s, n + 1);
    return p;
}

static void copy_trunc(char *dst, size_t cap, const char *src) {
    if (!dst || cap == 0) return;
    size_t n = strlen(src);
    if (n >= cap) n = cap - 1;
    memcpy(dst, src, n);
    dst[n] = '\0';
}

/* CRC-32 (IEEE 802.3 / zlib polynomial), as Python's zlib.crc32. */
static uint32_t crc_table[256];
static pthread_once_t crc_once = PTHREAD_ONCE_INIT;

static void crc_init(void) {
    for (uint32_t i = 0; i < 256; i++) {
        uint32_t c = i;
        for (int k = 0; k < 8; k++) c = (c & 1u) ? 0xEDB88320u ^ (c >> 1) : c >> 1;
        crc_table[i] = c;
    }
}

static uint32_t crc32_ieee(const unsigned char *p, size_t n) {
    (void)pthread_once(&crc_once, crc_init);
    uint32_t c = 0xFFFFFFFFu;
    for (size_t i = 0; i < n; i++) c = crc_table[(c ^ p[i]) & 0xFFu] ^ (c >> 8);
    return c ^ 0xFFFFFFFFu;
}

/* Read exactly n bytes at offset off (pread: no shared file position). */
static heph_status pread_exact(int fd, uint64_t off, void *buf, size_t n) {
    unsigned char *p = buf;
    while (n > 0) {
        if (off > (uint64_t)INT64_MAX) return HEPH_E_FORMAT;
        size_t chunk = n > (size_t)SSIZE_MAX ? (size_t)SSIZE_MAX : n;
        ssize_t r = pread(fd, p, chunk, (off_t)off);
        if (r < 0) {
            if (errno == EINTR) continue;
            return HEPH_E_IO;
        }
        if (r == 0) return HEPH_E_IO;   /* file shrank */
        p += r;
        n -= (size_t)r;
        off += (uint64_t)r;
    }
    return HEPH_OK;
}

/* ---- C-locale number conversion ----------------------------------------- */
static locale_t c_locale = (locale_t)0;
static pthread_once_t c_locale_once = PTHREAD_ONCE_INIT;

static void c_locale_init(void) { c_locale = newlocale(LC_NUMERIC_MASK, "C", (locale_t)0); }

/* JSON number grammar: -?(0|[1-9][0-9]*)(\.[0-9]+)?([eE][+-]?[0-9]+)?
 * (rejects hex floats, inf/nan, leading '+', '.5', '5.' accepted by strtod). */
static int json_number_ok(const char *s, int integer_only) {
    const char *p = s;
    if (*p == '-') p++;
    if (*p == '0') p++;
    else if (*p >= '1' && *p <= '9') { while (*p >= '0' && *p <= '9') p++; }
    else return 0;
    if (*p == '.') {
        if (integer_only) return 0;
        p++;
        if (!(*p >= '0' && *p <= '9')) return 0;
        while (*p >= '0' && *p <= '9') p++;
    }
    if (*p == 'e' || *p == 'E') {
        if (integer_only) return 0;
        p++;
        if (*p == '+' || *p == '-') p++;
        if (!(*p >= '0' && *p <= '9')) return 0;
        while (*p >= '0' && *p <= '9') p++;
    }
    return *p == '\0';
}

static int strtod_c(const char *s, double *out) {
    (void)pthread_once(&c_locale_once, c_locale_init);
    if (c_locale == (locale_t)0) return 0;
    locale_t prev = uselocale(c_locale);    /* per-thread: no global effect */
    if (prev == (locale_t)0) return 0;
    char *end = NULL;
    errno = 0;
    double v = strtod(s, &end);
    int err = errno;
    uselocale(prev);
    if (end == s || *end != '\0' || err == ERANGE || !isfinite(v)) return 0;
    if (v != 0.0 && fabs(v) < DBL_MIN) return 0;             /* subnormal */
    if (v == 0.0) {                                           /* non-zero literal -> 0 */
        for (const char *p = s; *p && *p != 'e' && *p != 'E'; p++)
            if (*p >= '1' && *p <= '9') return 0;
    }
    *out = v;
    return 1;
}

/* ---- strict JSON validation ---------------------------------------------
 * jsmn tokenizes leniently (it does not enforce separators, rejects some
 * valid input and accepts some invalid input). Before tokenizing, the header
 * is checked against the full JSON grammar (RFC 8259) with the same extra
 * rules as the Python reader: strict UTF-8 (no overlongs, surrogates or
 * > U+10FFFF), no control characters in strings, valid escapes, nesting
 * depth <= MAX_JSON_DEPTH. Duplicate keys are rejected after tokenizing.
 * Iterative: no recursion on untrusted input. */
#define MAX_JSON_DEPTH 512

static size_t ws(const unsigned char *s, size_t n, size_t i) {
    while (i < n && (s[i] == ' ' || s[i] == '\t' || s[i] == '\n' || s[i] == '\r')) i++;
    return i;
}

static int hexd(unsigned char c) {
    return (c >= '0' && c <= '9') || (c >= 'a' && c <= 'f') || (c >= 'A' && c <= 'F');
}

/* Validate a string starting at s[i] == '"'; returns index after it or 0. */
static size_t json_string(const unsigned char *s, size_t n, size_t i) {
    i++;
    while (i < n) {
        unsigned char c = s[i];
        if (c == '"') return i + 1;
        if (c < 0x20) return 0;
        if (c == '\\') {
            if (++i >= n) return 0;
            c = s[i];
            if (c == 'u') {
                if (i + 4 >= n || !hexd(s[i + 1]) || !hexd(s[i + 2]) || !hexd(s[i + 3]) || !hexd(s[i + 4]))
                    return 0;
                i += 5;
            } else if (c == '"' || c == '\\' || c == '/' || c == 'b' || c == 'f' || c == 'n' ||
                       c == 'r' || c == 't') {
                i++;
            } else {
                return 0;
            }
            continue;
        }
        if (c < 0x80) { i++; continue; }
        /* strict UTF-8 */
        size_t len;
        uint32_t cp;
        if (c >= 0xC2 && c <= 0xDF) { len = 2; cp = c & 0x1Fu; }
        else if (c >= 0xE0 && c <= 0xEF) { len = 3; cp = c & 0x0Fu; }
        else if (c >= 0xF0 && c <= 0xF4) { len = 4; cp = c & 0x07u; }
        else return 0;
        if (i + len > n) return 0;
        for (size_t k = 1; k < len; k++) {
            if ((s[i + k] & 0xC0u) != 0x80u) return 0;
            cp = (cp << 6) | (s[i + k] & 0x3Fu);
        }
        if ((len == 3 && (cp < 0x800 || (cp >= 0xD800 && cp <= 0xDFFF))) ||
            (len == 4 && (cp < 0x10000 || cp > 0x10FFFF)))
            return 0;
        i += len;
    }
    return 0;
}

static size_t json_number(const unsigned char *s, size_t n, size_t i) {
    if (i < n && s[i] == '-') i++;
    if (i < n && s[i] == '0') i++;
    else if (i < n && s[i] >= '1' && s[i] <= '9') { while (i < n && s[i] >= '0' && s[i] <= '9') i++; }
    else return 0;
    if (i < n && s[i] == '.') {
        i++;
        if (!(i < n && s[i] >= '0' && s[i] <= '9')) return 0;
        while (i < n && s[i] >= '0' && s[i] <= '9') i++;
    }
    if (i < n && (s[i] == 'e' || s[i] == 'E')) {
        i++;
        if (i < n && (s[i] == '+' || s[i] == '-')) i++;
        if (!(i < n && s[i] >= '0' && s[i] <= '9')) return 0;
        while (i < n && s[i] >= '0' && s[i] <= '9') i++;
    }
    return i;
}

static int json_strict(const unsigned char *s, size_t n) {
    unsigned char stack[MAX_JSON_DEPTH];
    size_t depth = 0, i = ws(s, n, 0);
    enum { VALUE, AFTER } state = VALUE;
    for (;;) {
        if (state == VALUE) {
            if (i >= n) return 0;
            unsigned char c = s[i];
            if (c == '{' || c == '[') {
                if (depth == MAX_JSON_DEPTH) return 0;
                stack[depth++] = c;
                i = ws(s, n, i + 1);
                if (i < n && s[i] == (c == '{' ? '}' : ']')) { depth--; i++; state = AFTER; continue; }
                if (c == '{') {   /* first key */
                    if (i >= n || s[i] != '"' || !(i = json_string(s, n, i))) return 0;
                    i = ws(s, n, i);
                    if (i >= n || s[i] != ':') return 0;
                    i = ws(s, n, i + 1);
                }
                continue;         /* parse the value */
            }
            if (c == '"') { if (!(i = json_string(s, n, i))) return 0; }
            else if (c == '-' || (c >= '0' && c <= '9')) {
                size_t start = i;
                if (!(i = json_number(s, n, i)) || i - start > MAX_NUMBER_CHARS) return 0;
                char buf[MAX_NUMBER_CHARS + 1];
                double v;
                memcpy(buf, s + start, i - start);
                buf[i - start] = '\0';
                if (!strtod_c(buf, &v)) return 0;
            }
            else if (n - i >= 4 && memcmp(s + i, "true", 4) == 0) i += 4;
            else if (n - i >= 5 && memcmp(s + i, "false", 5) == 0) i += 5;
            else if (n - i >= 4 && memcmp(s + i, "null", 4) == 0) i += 4;
            else return 0;
            state = AFTER;
        } else {
            i = ws(s, n, i);
            if (depth == 0) return i == n;
            unsigned char top = stack[depth - 1];
            if (i >= n) return 0;
            if (s[i] == ',') {
                i = ws(s, n, i + 1);
                if (top == '{') {
                    if (i >= n || s[i] != '"' || !(i = json_string(s, n, i))) return 0;
                    i = ws(s, n, i);
                    if (i >= n || s[i] != ':') return 0;
                    i = ws(s, n, i + 1);
                }
                state = VALUE;
            } else if (s[i] == (top == '{' ? '}' : ']')) {
                depth--;
                i++;
            } else {
                return 0;
            }
        }
    }
}

/* ---- JSON (jsmn tokens) ------------------------------------------------ */
typedef struct {
    const char *js;
    const jsmntok_t *t;
    int ntok;
    const int *end;          /* end[i]: index just past the subtree rooted at i */
} json_t;

/* One O(ntok) pass computing every subtree's end (preorder tokens).
 * json_strict() bounds container nesting to MAX_JSON_DEPTH, so the jsmn
 * token stack (containers + object keys) never exceeds 2*MAX_JSON_DEPTH + 4. */
#define END_STACK_CAP (2 * MAX_JSON_DEPTH + 4)
static int compute_ends(const jsmntok_t *t, int ntok, int *end) {
    int stk[END_STACK_CAP], rem[END_STACK_CAP];
    int sp = 0;
    for (int i = 0; i < ntok; i++) {
        if (sp > 0) {
            if (rem[sp - 1] <= 0) return 0;            /* more children than declared */
            rem[sp - 1]--;
        }
        if (t[i].size < 0 || sp >= END_STACK_CAP) return 0;
        stk[sp] = i;
        rem[sp] = t[i].size;
        sp++;
        while (sp > 0 && rem[sp - 1] == 0) { end[stk[sp - 1]] = i + 1; sp--; }
    }
    return sp == 0;                                    /* 0 if children missing */
}

static int tok_len(const json_t *j, int i) { return j->t[i].end - j->t[i].start; }

/* Index just past the subtree rooted at i, or -1. O(1). */
static int tok_skip(const json_t *j, int i) {
    if (i < 0 || i >= j->ntok) return -1;
    return j->end[i];
}

static int tok_streq(const json_t *j, int i, const char *s) {
    size_t n = strlen(s);
    return j->t[i].type == JSMN_STRING && (size_t)tok_len(j, i) == n &&
           memcmp(j->js + j->t[i].start, s, n) == 0;
}

/* Value token for `key` in object at index obj, or -1 (also on malformed). */
static int obj_get(const json_t *j, int obj, const char *key) {
    if (obj < 0 || obj >= j->ntok || j->t[obj].type != JSMN_OBJECT) return -1;
    int i = obj + 1;
    for (int k = 0; k < j->t[obj].size; k++) {
        if (i + 1 >= j->ntok || j->t[i].type != JSMN_STRING) return -1;
        if (tok_streq(j, i, key)) return i + 1;
        i = tok_skip(j, i + 1);
        if (i < 0) return -1;
    }
    return -1;
}

/* Every object's keys must be distinct, keys are at most MAX_KEY_BYTES and
 * an object has at most MAX_OBJECT_KEYS keys. Keys of each object are sorted
 * (length, then bytes) and adjacent pairs compared: O(K log K) per object,
 * O(ntok) skipping overall. Byte-wise comparison: keys that differ only by
 * JSON escapes (never written by our tools) are treated as distinct, while the
 * Python reader compares decoded strings. Returns 1 ok, 0 bad, -1 no memory. */
#define MAX_OBJECT_KEYS 4096
static const json_t *g_sort_json;   /* qsort context; only used under g_sort_lock */
static pthread_mutex_t g_sort_lock = PTHREAD_MUTEX_INITIALIZER;

static int key_cmp(const void *pa, const void *pb) {
    const json_t *j = g_sort_json;
    int a = *(const int *)pa, b = *(const int *)pb;
    int la = tok_len(j, a), lb = tok_len(j, b);
    if (la != lb) return la < lb ? -1 : 1;
    return memcmp(j->js + j->t[a].start, j->js + j->t[b].start, (size_t)la);
}

static int no_duplicate_keys(const json_t *j) {
    int *keys = malloc(MAX_OBJECT_KEYS * sizeof *keys);
    int ok = 1;
    if (!keys) return -1;
    for (int o = 0; o < j->ntok && ok; o++) {
        if (j->t[o].type != JSMN_OBJECT) continue;
        if (j->t[o].size > MAX_OBJECT_KEYS) { ok = 0; break; }
        int a = o + 1, nk = 0;
        for (int k = 0; k < j->t[o].size; k++) {
            if (a < 0 || a + 1 >= j->ntok || tok_len(j, a) > MAX_KEY_BYTES) { ok = 0; break; }
            keys[nk++] = a;
            a = tok_skip(j, a + 1);
        }
        if (!ok || nk < 2) continue;
        pthread_mutex_lock(&g_sort_lock);
        g_sort_json = j;
        qsort(keys, (size_t)nk, sizeof *keys, key_cmp);
        for (int x = 1; x < nk && ok; x++)
            if (key_cmp(&keys[x - 1], &keys[x]) == 0) ok = 0;
        g_sort_json = NULL;
        pthread_mutex_unlock(&g_sort_lock);
    }
    free(keys);
    return ok;
}

static int tok_copy(const json_t *j, int i, char *buf, size_t cap) {
    if (i < 0) return 0;
    int len = tok_len(j, i);
    if (len < 0 || (size_t)len >= cap) return 0;
    memcpy(buf, j->js + j->t[i].start, (size_t)len);
    buf[len] = '\0';
    return 1;
}

static int tok_double(const json_t *j, int i, double *out) {
    char buf[64];
    if (i < 0 || j->t[i].type != JSMN_PRIMITIVE || !tok_copy(j, i, buf, sizeof buf)) return 0;
    return json_number_ok(buf, 0) && strtod_c(buf, out);
}

static int tok_ll(const json_t *j, int i, long long *out) {
    char buf[32];
    if (i < 0 || j->t[i].type != JSMN_PRIMITIVE || !tok_copy(j, i, buf, sizeof buf)) return 0;
    if (!json_number_ok(buf, 1)) return 0;
    char *end = NULL;
    errno = 0;
    long long v = strtoll(buf, &end, 10);     /* integers: locale-independent */
    if (end == buf || *end != '\0' || errno == ERANGE) return 0;
    *out = v;
    return 1;
}

static int tok_u64(const json_t *j, int i, uint64_t *out) {
    long long v;
    if (!tok_ll(j, i, &v) || v < 0) return 0;
    *out = (uint64_t)v;
    return 1;
}

static int tok_bool(const json_t *j, int i, int *out) {
    if (i < 0 || j->t[i].type != JSMN_PRIMITIVE) return 0;
    if (tok_len(j, i) == 4 && memcmp(j->js + j->t[i].start, "true", 4) == 0) { *out = 1; return 1; }
    if (tok_len(j, i) == 5 && memcmp(j->js + j->t[i].start, "false", 5) == 0) { *out = 0; return 1; }
    return 0;
}

static int tok_span(const json_t *j, int i, double *lo, double *hi) {
    return i >= 0 && j->t[i].type == JSMN_ARRAY && j->t[i].size == 2 &&
           tok_double(j, i + 1, lo) && tok_double(j, i + 2, hi) && *lo < *hi;
}

static int name_ok(const char *s) {
    if (!*s || strcmp(s, "earth") == 0 || strcmp(s, "ssb") == 0) return 0;  /* reserved */
    for (; *s; s++) {
        char c = *s;
        if (!((c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z') || (c >= '0' && c <= '9') ||
              c == '_' || c == '.' || c == '-'))
            return 0;
    }
    return 1;
}

/* ---- header parsing ------------------------------------------------------ */
static heph_status parse_segment(const json_t *j, int obj, body_t *b, const file_t *f,
                                 uint64_t data_len, double parent_lo, double parent_hi) {
    if (j->t[obj].type != JSMN_OBJECT) return HEPH_E_FORMAT;
    if (!tok_ll(j, obj_get(j, obj, "i0"), &b->i0) || b->i0 < -MAX_SLICES || b->i0 > MAX_SLICES)
        return HEPH_E_FORMAT;
    if (!tok_ll(j, obj_get(j, obj, "nslices"), &b->nslices) || b->nslices < 1 ||
        b->nslices > MAX_SLICES)
        return HEPH_E_FORMAT;
    if (!tok_u64(j, obj_get(j, obj, "offset"), &b->offset)) return HEPH_E_FORMAT;
    if (!tok_u64(j, obj_get(j, obj, "nbytes"), &b->nbytes) || b->nbytes == 0) return HEPH_E_FORMAT;
    uint64_t end;
    if (!add_u64(b->offset, b->nbytes, &end) || end > data_len) return HEPH_E_FORMAT;
    if (b->nbytes > (uint64_t)MAX_BODY_BYTES) return HEPH_E_NOMEM;

    /* decoded size limits: no segment may decode to more than MAX_BODY_BYTES */
    size_t per, count, coef_bytes, maxraw;
    if (!mul_size((size_t)b->nslices, (size_t)b->nchan, &per) ||
        !mul_size(per, (size_t)b->n + 1, &count) || !mul_size(count, sizeof(double), &coef_bytes) ||
        !mul_size(count, 10, &maxraw))
        return HEPH_E_FORMAT;
    if (coef_bytes > MAX_BODY_BYTES) return HEPH_E_NOMEM;

    b->has_crc = 0;
    b->has_raw_len = 0;
    int i = obj_get(j, obj, "crc32");
    if (i >= 0) {
        uint64_t c;
        if (!tok_u64(j, i, &c) || c > 0xFFFFFFFFu) return HEPH_E_FORMAT;
        b->crc32 = (uint32_t)c;
        b->has_crc = 1;
    }
    i = obj_get(j, obj, "raw_len");
    if (i >= 0) {
        if (!tok_u64(j, i, &b->raw_len) || b->raw_len < count || b->raw_len > maxraw)
            return HEPH_E_FORMAT;
        b->has_raw_len = 1;
    }
    i = obj_get(j, obj, "span");
    if (i < 0 || !tok_span(j, i, &b->span_lo, &b->span_hi) || b->span_lo < parent_lo ||
        b->span_hi > parent_hi)
        return HEPH_E_FORMAT;
    double slo = f->grid0 + (double)b->i0 * b->L;
    double shi = f->grid0 + (double)(b->i0 + b->nslices) * b->L;
    double eps = 0.25 * b->L * X_TOL;
    if (!isfinite(slo) || !isfinite(shi) || b->span_lo < slo - eps || b->span_hi > shi + eps)
        return HEPH_E_FORMAT;
    return HEPH_OK;
}

static heph_status parse_body_meta(const json_t *j, int obj, body_t *b, const file_t *f) {
    char frame[16];
    long long ll;
    if (j->t[obj].type != JSMN_OBJECT) return HEPH_E_FORMAT;
    int nm = obj_get(j, obj, "name");
    if (nm < 0 || j->t[nm].type != JSMN_STRING || !tok_copy(j, nm, b->name, sizeof b->name) ||
        !name_ok(b->name))
        return HEPH_E_FORMAT;
    if (!tok_ll(j, obj_get(j, obj, "id"), &b->id)) return HEPH_E_FORMAT;
    int fr = obj_get(j, obj, "frame");
    if (fr < 0 || j->t[fr].type != JSMN_STRING || !tok_copy(j, fr, frame, sizeof frame))
        return HEPH_E_FORMAT;
    if (strcmp(frame, "ssb") == 0) b->frame = FR_SSB;
    else if (strcmp(frame, "geo") == 0) b->frame = FR_GEO;
    else if (strcmp(frame, "helio") == 0) b->frame = FR_HELIO;
    else if (strcmp(frame, "elem") == 0) b->frame = FR_ELEM;
    else return HEPH_E_FORMAT;

    if (!tok_ll(j, obj_get(j, obj, "n"), &ll) || ll < 0 || ll > MAX_DEGREE) return HEPH_E_FORMAT;
    b->n = (int)ll;
    if (!tok_ll(j, obj_get(j, obj, "nchan"), &ll)) return HEPH_E_FORMAT;
    if (!((b->frame == FR_ELEM && ll == 6) || (b->frame != FR_ELEM && ll == 3))) return HEPH_E_FORMAT;
    b->nchan = (int)ll;
    if (!tok_double(j, obj_get(j, obj, "L"), &b->L) || !(b->L > 0.0)) return HEPH_E_FORMAT;
    if (!tok_double(j, obj_get(j, obj, "q"), &b->q) || !(b->q > 0.0)) return HEPH_E_FORMAT;
    if (!tok_bool(j, obj_get(j, obj, "delta"), &b->delta)) return HEPH_E_FORMAT;

    b->span_lo = f->span_lo;
    b->span_hi = f->span_hi;
    int i = obj_get(j, obj, "span");
    if (i >= 0 && (!tok_span(j, i, &b->span_lo, &b->span_hi) || b->span_lo < f->span_lo ||
                   b->span_hi > f->span_hi))
        return HEPH_E_FORMAT;
    i = obj_get(j, obj, "precise_span");
    if (i >= 0) {
        if (!tok_span(j, i, &b->precise_lo, &b->precise_hi)) return HEPH_E_FORMAT;
        b->has_precise = 1;
    }
    i = obj_get(j, obj, "usable_span");
    if (i >= 0) {
        if (!tok_span(j, i, &b->usable_lo, &b->usable_hi)) return HEPH_E_FORMAT;
        b->has_usable = 1;
    }
    if (b->frame == FR_ELEM) {
        int s = obj_get(j, obj, "scale");
        if (!tok_double(j, obj_get(j, obj, "mu"), &b->mu) || !(b->mu > 0.0)) return HEPH_E_FORMAT;
        if (!tok_double(j, obj_get(j, obj, "t0"), &b->t0)) return HEPH_E_FORMAT;
        if (!tok_double(j, obj_get(j, obj, "L0"), &b->L0)) return HEPH_E_FORMAT;
        if (!tok_double(j, obj_get(j, obj, "nmot"), &b->nmot)) return HEPH_E_FORMAT;
        if (s < 0 || j->t[s].type != JSMN_ARRAY || j->t[s].size != 6) return HEPH_E_FORMAT;
        for (int k = 0; k < 6; k++)
            if (!tok_double(j, s + 1 + k, &b->scale[k]) || !(fabs(b->scale[k]) > 0.0))
                return HEPH_E_FORMAT;
    }
    return HEPH_OK;
}

static heph_status parse_constants(const json_t *j, int obj, file_t *f) {
    if (obj < 0) return HEPH_OK;
    if (j->t[obj].type != JSMN_OBJECT || j->t[obj].size > MAX_CONSTANTS) return HEPH_E_FORMAT;
    int i = obj + 1;
    for (int k = 0; k < j->t[obj].size; k++) {
        constant_t *c = &f->consts[f->nconsts];
        if (i + 1 >= j->ntok || j->t[i].type != JSMN_STRING) return HEPH_E_FORMAT;
        if (tok_len(j, i) < 1 || tok_len(j, i) > MAX_CONSTANT_NAME ||
            !tok_copy(j, i, c->key, sizeof c->key))
            return HEPH_E_FORMAT;
        if (!tok_double(j, i + 1, &c->value) || !(c->value > 0.0)) return HEPH_E_FORMAT;
        f->nconsts++;
        i = tok_skip(j, i + 1);
        if (i < 0) return HEPH_E_FORMAT;
    }
    return HEPH_OK;
}

static const double *file_constant(const file_t *f, const char *key) {
    for (size_t i = 0; i < f->nconsts; i++)
        if (strcmp(f->consts[i].key, key) == 0) return &f->consts[i].value;
    return NULL;
}

static heph_status open_file(const char *path, file_t *f) {
    heph_status st = HEPH_E_FORMAT;
    char *hdr = NULL;
    jsmntok_t *tok = NULL;
    int *ends = NULL;
    size_t *first_segs = NULL;
    unsigned char head[8];
    struct stat sb;

    f->fd = -1;
    f->path = xstrdup(path);
    if (!f->path) { st = HEPH_E_NOMEM; goto out; }
    f->fd = open(path, O_RDONLY | O_CLOEXEC);
    if (f->fd < 0) { st = HEPH_E_IO; goto out; }
    if (fstat(f->fd, &sb) != 0 || !S_ISREG(sb.st_mode) || sb.st_size < 0) { st = HEPH_E_IO; goto out; }
    f->file_size = (uint64_t)sb.st_size;
    if (f->file_size < 8) goto out;
    if ((st = pread_exact(f->fd, 0, head, 8)) != HEPH_OK) goto out;
    st = HEPH_E_FORMAT;
    if (memcmp(head, "HEPH", 4) != 0) goto out;
    uint32_t hl = (uint32_t)head[4] | (uint32_t)head[5] << 8 | (uint32_t)head[6] << 16 |
                  (uint32_t)head[7] << 24;
    if (hl == 0 || hl > MAX_HEADER_BYTES || (uint64_t)hl > f->file_size - 8) goto out;
    f->data0 = 8u + (uint64_t)hl;
    hdr = malloc((size_t)hl + 1);
    if (!hdr) { st = HEPH_E_NOMEM; goto out; }
    if ((st = pread_exact(f->fd, 8, hdr, hl)) != HEPH_OK) goto out;
    hdr[hl] = '\0';
    st = HEPH_E_FORMAT;

    if (!json_strict((const unsigned char *)hdr, hl)) goto out;
    jsmn_parser p;
    jsmn_init(&p);
    int ntok = jsmn_parse(&p, hdr, hl, NULL, 0);
    if (ntok <= 0) goto out;
    size_t tbytes;
    if (!mul_size((size_t)ntok, sizeof *tok, &tbytes)) goto out;
    tok = malloc(tbytes);
    if (!tok) { st = HEPH_E_NOMEM; goto out; }
    jsmn_init(&p);
    if (jsmn_parse(&p, hdr, hl, tok, (unsigned int)ntok) != ntok) goto out;
    ends = malloc((size_t)ntok * sizeof *ends);
    if (!ends) { st = HEPH_E_NOMEM; goto out; }
    int ce = compute_ends(tok, ntok, ends);
    if (ce < 0) { st = HEPH_E_NOMEM; goto out; }
    if (ce == 0) goto out;
    json_t j = {hdr, tok, ntok, ends};
    if (tok[0].type != JSMN_OBJECT) goto out;
    int nd = no_duplicate_keys(&j);
    if (nd < 0) { st = HEPH_E_NOMEM; goto out; }
    if (nd == 0) goto out;

    int fm = obj_get(&j, 0, "format");
    char fmt[16];
    if (fm < 0 || tok[fm].type != JSMN_STRING || !tok_copy(&j, fm, fmt, sizeof fmt)) goto out;
    if (strcmp(fmt, "HEPH2") != 0) goto out;
    if (!tok_double(&j, obj_get(&j, 0, "grid0"), &f->grid0)) goto out;
    if (!tok_span(&j, obj_get(&j, 0, "span"), &f->span_lo, &f->span_hi)) goto out;
    if ((st = parse_constants(&j, obj_get(&j, 0, "constants"), f)) != HEPH_OK) goto out;
    st = HEPH_E_FORMAT;
    int bl = obj_get(&j, 0, "bodies");
    if (bl < 0 || tok[bl].type != JSMN_ARRAY || tok[bl].size < 1 || tok[bl].size > MAX_BODIES_PER_FILE)
        goto out;
    size_t nentries = (size_t)tok[bl].size;
    /* Pass 1: count total segments (sum of len(chunks) across HEPH2 bodies) */
    size_t nsegs = 0;
    int i = bl + 1;
    for (size_t k = 0; k < nentries; k++) {
        if (i < 0 || i >= ntok || tok[i].type != JSMN_OBJECT) goto out;
        int ch = obj_get(&j, i, "chunks");
        if (ch < 0 || tok[ch].type != JSMN_ARRAY || tok[ch].size < 1 ||
            tok[ch].size > MAX_CHUNKS_PER_BODY)
            goto out;
        if ((size_t)tok[ch].size > MAX_SEGMENTS_PER_FILE - nsegs) goto out;
        nsegs += (size_t)tok[ch].size;
        i = tok_skip(&j, i);
    }
    f->nbodies = nsegs;
    f->bodies = calloc(f->nbodies, sizeof *f->bodies);
    if (!f->bodies) { st = HEPH_E_NOMEM; f->nbodies = 0; goto out; }
    for (size_t k = 0; k < f->nbodies; k++) {
        atomic_init(&f->bodies[k].coef, NULL);
        atomic_init(&f->bodies[k].sticky, HEPH_OK);
    }
    size_t fs_bytes;
    if (!mul_size(nentries, sizeof *first_segs, &fs_bytes)) goto out;
    first_segs = malloc(fs_bytes);
    if (!first_segs) { st = HEPH_E_NOMEM; goto out; }
    uint64_t data_len = f->file_size - f->data0;
    size_t seg = 0;
    i = bl + 1;
    for (size_t k = 0; k < nentries; k++) {
        body_t tmpl;
        memset(&tmpl, 0, sizeof tmpl);
        if ((st = parse_body_meta(&j, i, &tmpl, f)) != HEPH_OK) goto out;
        for (size_t m = 0; m < k; m++)
            if (strcmp(f->bodies[first_segs[m]].name, tmpl.name) == 0) { st = HEPH_E_FORMAT; goto out; }
        first_segs[k] = seg;
        tmpl.parent_lo = tmpl.span_lo;
        tmpl.parent_width = tmpl.span_hi - tmpl.span_lo;
        int ch = obj_get(&j, i, "chunks");
        if (ch < 0 || obj_get(&j, i, "i0") >= 0 || obj_get(&j, i, "nslices") >= 0 ||
            obj_get(&j, i, "offset") >= 0 || obj_get(&j, i, "nbytes") >= 0 ||
            obj_get(&j, i, "crc32") >= 0 || obj_get(&j, i, "raw_len") >= 0) {
            st = HEPH_E_FORMAT;
            goto out;
        }
        double blo = tmpl.span_lo, bhi = tmpl.span_hi, prev_hi = 0.0;
        int ci = ch + 1;
        for (int c = 0; c < tok[ch].size; c++) {
            if (ci < 0 || ci >= ntok) { st = HEPH_E_FORMAT; goto out; }
            body_t *dst = &f->bodies[seg];
            memcpy(dst, &tmpl, offsetof(body_t, coef));
            if ((st = parse_segment(&j, ci, dst, f, data_len, blo, bhi)) != HEPH_OK)
                goto out;
            if (c > 0 && dst->span_lo < prev_hi) { st = HEPH_E_FORMAT; goto out; }
            prev_hi = dst->span_hi;
            seg++;
            ci = tok_skip(&j, ci);
        }
        i = tok_skip(&j, i);
    }
    if (pthread_mutex_init(&f->lock, NULL) != 0) { st = HEPH_E_NOMEM; goto out; }
    f->lock_init = 1;
    st = HEPH_OK;
out:
    free(first_segs);
    free(ends);
    free(tok);
    free(hdr);
    return st;   /* on error the caller frees f via free_file() */
}

static void free_file(file_t *f) {
    if (!f) return;
    if (f->bodies)
        for (size_t k = 0; k < f->nbodies; k++)
            free(atomic_load_explicit(&f->bodies[k].coef, memory_order_relaxed));
    free(f->bodies);
    free(f->path);
    if (f->fd >= 0) close(f->fd);
    if (f->lock_init) pthread_mutex_destroy(&f->lock);
    memset(f, 0, sizeof *f);
    f->fd = -1;
}

/* ---- body decoding ------------------------------------------------------- */
static heph_status lzma2_raw_decode(const unsigned char *in, size_t in_len, unsigned char *out,
                                    size_t out_cap, size_t *out_len) {
    /* Decoder-only: only the dictionary size matters (lc/lp/pb are carried in
     * the LZMA2 chunks). Any match distance is bounded by the bytes produced
     * so far, so a dictionary as large as the output always suffices. */
    lzma_options_lzma opt;
    memset(&opt, 0, sizeof opt);
    opt.dict_size = out_cap < LZMA_DICT_SIZE_MIN ? LZMA_DICT_SIZE_MIN
                    : out_cap > (size_t)(UINT32_C(1) << 30) ? (UINT32_C(1) << 30)
                    : (uint32_t)out_cap;
    opt.lc = LZMA_LC_DEFAULT;
    opt.lp = LZMA_LP_DEFAULT;
    opt.pb = LZMA_PB_DEFAULT;
    lzma_filter filters[2] = {{LZMA_FILTER_LZMA2, &opt}, {LZMA_VLI_UNKNOWN, NULL}};
    size_t in_pos = 0, out_pos = 0;
    lzma_ret r = lzma_raw_buffer_decode(filters, NULL, in, &in_pos, in_len, out, &out_pos, out_cap);
    if (r == LZMA_MEM_ERROR) return HEPH_E_NOMEM;
    if (r != LZMA_OK || in_pos != in_len) return HEPH_E_CORRUPT;
    *out_len = out_pos;
    return HEPH_OK;
}

/* Call with f->lock held. Returns the new array via *out (caller publishes). */
static heph_status decode_body(file_t *f, body_t *b, double **out_coef) {
    heph_status st;
    unsigned char *blob = NULL, *raw = NULL;
    double *coef = NULL;
    size_t per, count, raw_cap, coef_bytes, raw_len = 0;

    if (!mul_size((size_t)b->nslices, (size_t)b->nchan, &per) ||
        !mul_size(per, (size_t)b->n + 1, &count) || !mul_size(count, sizeof *coef, &coef_bytes))
        return HEPH_E_FORMAT;
    if (b->has_raw_len) raw_cap = (size_t)b->raw_len;
    else if (!mul_size(count, 10, &raw_cap)) return HEPH_E_FORMAT;
    if (coef_bytes > MAX_BODY_BYTES) return HEPH_E_NOMEM;   /* raw_cap <= 10*count is then bounded too */

    blob = malloc((size_t)b->nbytes);
    raw = malloc(raw_cap);
    coef = malloc(coef_bytes);
    if (!blob || !raw || !coef) { st = HEPH_E_NOMEM; goto out; }

    uint64_t off;
    if (!add_u64(f->data0, b->offset, &off)) { st = HEPH_E_FORMAT; goto out; }
    if (f->fd < 0) { st = HEPH_E_IO; goto out; }
    if ((st = pread_exact(f->fd, off, blob, (size_t)b->nbytes)) != HEPH_OK) goto out;

    if (b->has_crc && crc32_ieee(blob, (size_t)b->nbytes) != b->crc32) { st = HEPH_E_CORRUPT; goto out; }
    if ((st = lzma2_raw_decode(blob, (size_t)b->nbytes, raw, raw_cap, &raw_len)) != HEPH_OK) goto out;
    if (b->has_raw_len && raw_len != raw_cap) { st = HEPH_E_CORRUPT; goto out; }

    /* Stream order: column (chan c, degree k) major, slice minor; zigzag
     * varints; optional delta coding along slices within a column. */
    st = HEPH_E_CORRUPT;
    size_t pos = 0;
    const size_t ns = (size_t)b->nslices, nk = (size_t)b->n + 1, nc = (size_t)b->nchan;
    for (size_t c = 0; c < nc; c++) {
        for (size_t k = 0; k < nk; k++) {
            int64_t acc = 0;
            for (size_t s = 0; s < ns; s++) {
                uint64_t u = 0;
                unsigned shift = 0;
                for (;;) {
                    if (pos >= raw_len) goto out;
                    unsigned char byte = raw[pos++];
                    if (shift == 63 && (byte & 0x7Eu)) goto out;   /* > 64 bits */
                    u |= (uint64_t)(byte & 0x7Fu) << shift;
                    if (!(byte & 0x80u)) break;
                    shift += 7;
                    if (shift > 63) goto out;
                }
                int64_t v = (int64_t)(u >> 1) ^ -(int64_t)(u & 1u);
                if (b->delta) {
                    if (__builtin_add_overflow(acc, v, &acc)) goto out;
                    v = acc;
                }
                double val = (double)v * b->q;
                if (!isfinite(val)) goto out;
                coef[(s * nc + c) * nk + k] = val;
            }
        }
    }
    if (pos != raw_len) goto out;   /* trailing bytes: inconsistent stream */
    *out_coef = coef;
    coef = NULL;
    st = HEPH_OK;
out:
    free(coef);
    free(raw);
    free(blob);
    return st;
}

static heph_status body_coefs(file_t *f, body_t *b, const double **out) {
    const double *c = atomic_load_explicit(&b->coef, memory_order_acquire);
    if (c) {                                   /* fast path: lock-free */
        *out = c;
        return HEPH_OK;
    }
    int sticky = atomic_load_explicit(&b->sticky, memory_order_acquire);
    if (sticky != HEPH_OK) return (heph_status)sticky;
    heph_status st = HEPH_OK;
    if (pthread_mutex_lock(&f->lock) != 0) return HEPH_E_IO;
    c = atomic_load_explicit(&b->coef, memory_order_acquire);
    sticky = atomic_load_explicit(&b->sticky, memory_order_acquire);
    if (!c && sticky == HEPH_OK) {
        double *nc = NULL;
        st = decode_body(f, b, &nc);
        if (st == HEPH_OK) {
            atomic_store_explicit(&b->coef, nc, memory_order_release);
            c = nc;
            /* nothing left to read from this file: release its descriptor */
            if (b->counted && f->pending > 0 && --f->pending == 0 && f->fd >= 0) {
                close(f->fd);
                f->fd = -1;
            }
        } else if (st == HEPH_E_CORRUPT || st == HEPH_E_FORMAT) {
            atomic_store_explicit(&b->sticky, (int)st, memory_order_release);
            if (b->counted && f->pending > 0 && --f->pending == 0 && f->fd >= 0) {
                close(f->fd);
                f->fd = -1;
            }
        }
    } else if (!c) {
        st = (heph_status)sticky;
    }
    pthread_mutex_unlock(&f->lock);
    *out = c;
    return st;
}

/* ---- evaluation ---------------------------------------------------------- */
/* Channels at jd using the slice that covers `anchor`. */
static heph_status channels(file_t *f, body_t *b, double jd, double anchor, double out[6]) {
    const double *c;
    heph_status st = body_coefs(f, b, &c);
    if (st != HEPH_OK) return st;
    double rel = (jd - f->grid0) / b->L - (double)b->i0;
    double rel_a = (anchor - f->grid0) / b->L - (double)b->i0;
    double idxf = floor(rel_a);
    if (idxf < 0.0) idxf = 0.0;
    if (idxf > (double)(b->nslices - 1)) idxf = (double)(b->nslices - 1);
    size_t idx = (size_t)idxf;
    double x = 2.0 * (rel - idxf) - 1.0;
    /* anchored evaluation may legitimately step 2|jd-anchor|/L past the slice,
     * capped at MAX_ANCHOR_SLIP so tiny L cannot extrapolate or pass Inf<=Inf */
    double slip = 2.0 * fabs(jd - anchor) / b->L;
    if (!isfinite(x) || !(slip <= MAX_ANCHOR_SLIP) || !(fabs(x) <= 1.0 + slip + X_TOL))
        return HEPH_E_CORRUPT;
    const size_t nk = (size_t)b->n + 1;
    for (int ch = 0; ch < b->nchan; ch++) {
        const double *a = c + (idx * (size_t)b->nchan + (size_t)ch) * nk;
        double b1 = 0.0, b2 = 0.0;   /* Clenshaw */
        for (size_t k = nk - 1; k >= 1; k--) {
            double t = 2.0 * x * b1 - b2 + a[k];
            b2 = b1;
            b1 = t;
        }
        out[ch] = x * b1 - b2 + a[0];
        if (!isfinite(out[ch])) return HEPH_E_CORRUPT;
    }
    return HEPH_OK;
}

static heph_status elements_to_position(const double el[6], double r[3]) {
    double a = el[0], h = el[1], k = el[2], p = el[3], q = el[4];
    double e2 = h * h + k * k;
    if (!(a > 0.0) || !(e2 < 1.0) || !isfinite(a) || !isfinite(p) || !isfinite(q) ||
        !isfinite(el[5]))
        return HEPH_E_CORRUPT;
    double lam = fmod(el[5], TWO_PI);       /* keep sin/cos arguments small */
    if (lam < 0.0) lam += TWO_PI;
    double F = lam;
    double res_tol = 1e-14 * (1.0 + fabs(lam));
    int converged = 0;
    for (int it = 0; it < 30; it++) {
        double sF = sin(F), cF = cos(F);
        double res = F - k * sF + h * cF - lam;
        if (fabs(res) <= res_tol) { converged = 1; break; }
        double den = 1.0 - k * cF - h * sF;     /* >= 1 - e > 0 in exact arithmetic */
        if (!(den > 0.0)) return HEPH_E_CORRUPT;
        double d2 = k * sF - h * cF;
        double hden = den - 0.5 * res * d2 / den;
        if (!(hden > 0.5 * den)) hden = den;
        double dF = res / hden;
        F -= dF;
        if (fabs(dF) <= 1e-14 * (1.0 + fabs(F))) { converged = 1; break; }
    }
    if (!converged) return HEPH_E_CORRUPT;
    double sF = sin(F), cF = cos(F);
    double s = sqrt(1.0 - e2), bb = 1.0 / (1.0 + s);
    double X1 = a * ((1.0 - h * h * bb) * cF + h * k * bb * sF - k);
    double Y1 = a * ((1.0 - k * k * bb) * sF + h * k * bb * cF - h);
    double w = 1.0 / (1.0 + p * p + q * q);
    double fv[3] = {w * (1.0 - p * p + q * q), w * 2.0 * p * q, -w * 2.0 * p};
    double gv[3] = {w * 2.0 * p * q, w * (1.0 + p * p - q * q), w * 2.0 * q};
    for (int i = 0; i < 3; i++) {
        r[i] = X1 * fv[i] + Y1 * gv[i];
        if (!isfinite(r[i])) return HEPH_E_CORRUPT;
    }
    return HEPH_OK;
}

static group_t *find_group(const heph_set *s, const char *name) {
    for (size_t i = 0; i < s->ngroups; i++)
        if (strcmp(s->groups[i].name, name) == 0) return &s->groups[i];
    return NULL;
}

static const route_t *find_route(const heph_set *s, const char *name, double anchor,
                                 heph_status *st) {
    const group_t *g = find_group(s, name);
    if (!g) { *st = HEPH_E_BODY; return NULL; }
    for (size_t i = 0; i < g->nroutes; i++)
        if (g->routes[i].reachable && anchor >= g->routes[i].lo && anchor <= g->routes[i].hi)
            return &g->routes[i];
    *st = HEPH_E_RANGE;
    return NULL;
}

static heph_status bary(heph_set *s, const char *body, double jd, double anchor, double out[3],
                        int depth);

static heph_status moon_geo(heph_set *s, double jd, double anchor, double out[3]) {
    heph_status st = HEPH_OK;
    const route_t *r = find_route(s, "moon", anchor, &st);
    if (!r) return st;
    if (r->body->frame != FR_GEO) return HEPH_E_FORMAT;
    double v[6];
    if ((st = channels(r->file, r->body, jd, anchor, v)) != HEPH_OK) return st;
    memcpy(out, v, 3 * sizeof *out);
    return HEPH_OK;
}

static heph_status bary(heph_set *s, const char *body, double jd, double anchor, double out[3],
                        int depth) {
    heph_status st = HEPH_OK;
    if (depth > MAX_FRAME_DEPTH) return HEPH_E_FORMAT;
    if (strcmp(body, "earth") == 0 || strcmp(body, "moon") == 0) {
        double emb[3], geo[3];
        if (!s->has_earth) return HEPH_E_NOMOON;
        if ((st = bary(s, "emb", jd, anchor, emb, depth + 1)) != HEPH_OK) return st;
        if ((st = moon_geo(s, jd, anchor, geo)) != HEPH_OK) return st;
        double kf = 1.0 / (1.0 + s->emrat);
        double km = strcmp(body, "earth") == 0 ? -kf : 1.0 - kf;
        for (int i = 0; i < 3; i++) out[i] = emb[i] + km * geo[i];
        return HEPH_OK;
    }
    const route_t *r = find_route(s, body, anchor, &st);
    if (!r) return st;
    double v[6], sun[3], hp[3];
    switch (r->body->frame) {
    case FR_SSB:
        if ((st = channels(r->file, r->body, jd, anchor, v)) != HEPH_OK) return st;
        memcpy(out, v, 3 * sizeof *out);
        return HEPH_OK;
    case FR_HELIO:
        if ((st = channels(r->file, r->body, jd, anchor, v)) != HEPH_OK) return st;
        if ((st = bary(s, "sun", jd, anchor, sun, depth + 1)) != HEPH_OK) return st;
        for (int i = 0; i < 3; i++) out[i] = v[i] + sun[i];
        return HEPH_OK;
    case FR_ELEM: {
        const body_t *b = r->body;
        if ((st = channels(r->file, r->body, jd, anchor, v)) != HEPH_OK) return st;
        double el[6];
        for (int i = 0; i < 6; i++) el[i] = v[i] / b->scale[i];
        el[5] += b->L0 + b->nmot * (jd - b->t0);
        if ((st = elements_to_position(el, hp)) != HEPH_OK) return st;
        if ((st = bary(s, "sun", jd, anchor, sun, depth + 1)) != HEPH_OK) return st;
        for (int i = 0; i < 3; i++) out[i] = hp[i] + sun[i];
        return HEPH_OK;
    }
    case FR_GEO:
    default:
        return HEPH_E_FORMAT;
    }
}

static heph_status position_anchored(heph_set *s, const char *body, double jd, double anchor,
                                     const char *center, double pos[3]) {
    heph_status st;
    if (!center) center = "ssb";
    if (strcmp(body, "moon") == 0 && strcmp(center, "earth") == 0) {   /* stored directly */
        if (!find_group(s, "moon")) return HEPH_E_BODY;
        return moon_geo(s, jd, anchor, pos);
    }
    double a[3], c[3] = {0.0, 0.0, 0.0};
    if ((st = bary(s, body, jd, anchor, a, 0)) != HEPH_OK) return st;
    if (strcmp(center, "ssb") != 0 && (st = bary(s, center, jd, anchor, c, 0)) != HEPH_OK) return st;
    for (int i = 0; i < 3; i++) {
        pos[i] = a[i] - c[i];
        if (!isfinite(pos[i])) return HEPH_E_CORRUPT;
    }
    return HEPH_OK;
}

/* ---- public API ---------------------------------------------------------- */
heph_status heph_position(heph_set *s, const char *body, double jd, const char *center,
                          double pos[3]) {
    if (!s || !body || !pos || !isfinite(jd)) return HEPH_E_ARG;
    return position_anchored(s, body, jd, jd, center, pos);
}

heph_status heph_state(heph_set *s, const char *body, double jd, const char *center,
                       double pos[3], double vel[3]) {
    if (!s || !body || !pos || !vel || !isfinite(jd)) return HEPH_E_ARG;
    double p1[3], p2[3];
    heph_status st = position_anchored(s, body, jd, jd, center, pos);
    if (st != HEPH_OK) return st;
    if ((st = position_anchored(s, body, jd - VEL_STEP_DAYS, jd, center, p1)) != HEPH_OK) return st;
    if ((st = position_anchored(s, body, jd + VEL_STEP_DAYS, jd, center, p2)) != HEPH_OK) return st;
    for (int i = 0; i < 3; i++) {
        vel[i] = (p2[i] - p1[i]) / (2.0 * VEL_STEP_DAYS);
        if (!isfinite(vel[i])) return HEPH_E_CORRUPT;
    }
    return HEPH_OK;
}

typedef struct { double lo, hi; } span_t;

static int span_cmp(const void *pa, const void *pb) {
    const span_t *a = pa, *b = pb;
    if (a->lo != b->lo) return a->lo < b->lo ? -1 : 1;
    return a->hi < b->hi ? -1 : a->hi > b->hi ? 1 : 0;
}

/* Merged intervals of a group's routes into a malloc'd array. */
static heph_status merged(const group_t *g, double **lo, double **hi, size_t *n) {
    *lo = *hi = NULL;
    *n = 0;
    size_t cnt = g->nroutes ? g->nroutes : 1, bytes, sbytes;
    if (!mul_size(cnt, sizeof(double), &bytes) || !mul_size(cnt, sizeof(span_t), &sbytes))
        return HEPH_E_NOMEM;
    double *L = malloc(bytes), *H = malloc(bytes);
    span_t *sp = malloc(sbytes);
    if (!L || !H || !sp) { free(L); free(H); free(sp); return HEPH_E_NOMEM; }
    for (size_t i = 0; i < g->nroutes; i++) sp[i] = (span_t){g->routes[i].lo, g->routes[i].hi};
    if (g->nroutes > 1) qsort(sp, g->nroutes, sizeof *sp, span_cmp);
    size_t m = 0;
    for (size_t i = 0; i < g->nroutes; i++) {
        double a = sp[i].lo, b = sp[i].hi;
        if (m && a <= H[m - 1]) { if (b > H[m - 1]) H[m - 1] = b; }
        else { L[m] = a; H[m] = b; m++; }
    }
    free(sp);
    *lo = L;
    *hi = H;
    *n = m;
    return HEPH_OK;
}

heph_status heph_coverage_intervals(const heph_set *s, const char *body, double *lo, double *hi,
                                    size_t cap, size_t *count) {
    if (!s || !body || !count || (cap && (!lo || !hi))) return HEPH_E_ARG;
    heph_status st;
    double *aL = NULL, *aH = NULL, *bL = NULL, *bH = NULL;
    size_t na = 0, nb = 0, m = 0;
    if (strcmp(body, "earth") == 0) {            /* earth = emb ∩ moon */
        const group_t *ge = find_group(s, "emb"), *gm = find_group(s, "moon");
        if (!s->has_earth || !ge || !gm) return HEPH_E_NOMOON;
        if ((st = merged(ge, &aL, &aH, &na)) != HEPH_OK) goto out;
        if ((st = merged(gm, &bL, &bH, &nb)) != HEPH_OK) goto out;
        size_t i = 0, k = 0;
        while (i < na && k < nb) {
            double l = fmax(aL[i], bL[k]), h = fmin(aH[i], bH[k]);
            if (l < h) {
                if (m < cap) { lo[m] = l; hi[m] = h; }
                m++;
            }
            if (aH[i] < bH[k]) i++;
            else k++;
        }
    } else {
        const group_t *g = find_group(s, body);
        if (!g) return HEPH_E_BODY;
        if ((st = merged(g, &aL, &aH, &na)) != HEPH_OK) goto out;
        for (size_t i = 0; i < na; i++) {
            if (m < cap) { lo[m] = aL[i]; hi[m] = aH[i]; }
            m++;
        }
    }
    *count = m;
    st = m ? HEPH_OK : HEPH_E_RANGE;
out:
    free(aL); free(aH); free(bL); free(bH);
    return st;
}

heph_status heph_coverage(const heph_set *s, const char *body, double *first, double *last) {
    if (!s || !body || !first || !last) return HEPH_E_ARG;
    size_t n = 0;
    heph_status st = heph_coverage_intervals(s, body, NULL, NULL, 0, &n);
    if (st != HEPH_OK) return st;
    size_t bytes;
    if (!mul_size(n, sizeof(double), &bytes)) return HEPH_E_NOMEM;
    double *lo = malloc(bytes), *hi = malloc(bytes);
    if (!lo || !hi) { free(lo); free(hi); return HEPH_E_NOMEM; }
    st = heph_coverage_intervals(s, body, lo, hi, n, &n);
    if (st == HEPH_OK) { *first = lo[0]; *last = hi[n - 1]; }
    free(lo);
    free(hi);
    return st;
}

heph_status heph_constant(const heph_set *s, const char *name, double *value) {
    if (!s || !name || !value) return HEPH_E_ARG;
    for (size_t i = 0; i < s->nfiles; i++) {
        const double *v = file_constant(&s->files[i], name);
        if (v) { *value = *v; return HEPH_OK; }
    }
    return HEPH_E_BODY;
}

heph_status heph_reliable_span(const heph_set *s, const char *body, int precise, double *first,
                               double *last) {
    if (!s || !body || !first || !last) return HEPH_E_ARG;
    const group_t *g = find_group(s, body);
    if (!g) return HEPH_E_BODY;
    for (size_t i = 0; i < g->nroutes; i++) {
        const body_t *b = g->routes[i].body;
        if (precise && b->has_precise) { *first = b->precise_lo; *last = b->precise_hi; return HEPH_OK; }
        if (!precise && b->has_usable) { *first = b->usable_lo; *last = b->usable_hi; return HEPH_OK; }
    }
    return HEPH_E_BODY;
}

size_t heph_body_count(const heph_set *s) {
    return s ? s->ngroups + (s->has_earth ? 1u : 0u) : 0u;
}

const char *heph_body_name(const heph_set *s, size_t i) {
    if (!s) return NULL;
    if (i < s->ngroups) return s->groups[i].name;
    if (i == s->ngroups && s->has_earth) return "earth";
    return NULL;
}

heph_status heph_preload(heph_set *s) {
    if (!s) return HEPH_E_ARG;
    for (size_t g = 0; g < s->ngroups; g++)
        for (size_t r = 0; r < s->groups[g].nroutes; r++) {
            route_t *rt = &s->groups[g].routes[r];
            if (!rt->reachable) continue;
            const double *c;
            heph_status st = body_coefs(rt->file, rt->body, &c);
            if (st != HEPH_OK) return st;
        }
    return HEPH_OK;
}

void heph_close(heph_set *s) {
    if (!s) return;
    for (size_t i = 0; i < s->ngroups; i++) free(s->groups[i].routes);
    free(s->groups);
    if (s->files)
        for (size_t i = 0; i < s->nfiles; i++) free_file(&s->files[i]);
    free(s->files);
    free(s);
}

static heph_status add_route(heph_set *s, size_t file_idx, file_t *f, body_t *b) {
    group_t *g = find_group(s, b->name);
    if (!g) {
        if (s->ngroups == s->gcap) {
            size_t nc = s->gcap ? s->gcap * 2 : 16, bytes;
            if (!mul_size(nc, sizeof *s->groups, &bytes)) return HEPH_E_NOMEM;
            group_t *ng = realloc(s->groups, bytes);
            if (!ng) return HEPH_E_NOMEM;
            s->groups = ng;
            s->gcap = nc;
        }
        g = &s->groups[s->ngroups++];
        memset(g, 0, sizeof *g);
        g->name = b->name;
    }
    if (g->nroutes == g->cap) {
        size_t nc = g->cap ? g->cap * 2 : 8, bytes;
        if (!mul_size(nc, sizeof *g->routes, &bytes)) return HEPH_E_NOMEM;
        route_t *nr = realloc(g->routes, bytes);
        if (!nr) return HEPH_E_NOMEM;
        g->routes = nr;
        g->cap = nc;
    }
    g->routes[g->nroutes++] = (route_t){
        b->span_lo, b->span_hi, b->parent_lo, b->parent_width, file_idx, f, b, 1
    };
    return HEPH_OK;
}

/* Priority: earliest parent body start, widest parent span (core beats lite),
 * deterministic file order, chunk order. */
static int route_cmp(const void *pa, const void *pb) {
    const route_t *a = pa, *b = pb;
    if (a->parent_lo != b->parent_lo) return a->parent_lo < b->parent_lo ? -1 : 1;
    if (a->parent_width != b->parent_width) return a->parent_width > b->parent_width ? -1 : 1;
    if (a->file_idx != b->file_idx) return a->file_idx < b->file_idx ? -1 : 1;
    if (a->lo != b->lo) return a->lo < b->lo ? -1 : 1;
    return a->hi < b->hi ? -1 : a->hi > b->hi ? 1 : 0;
}

/* A route is reachable unless earlier (higher-priority) routes cover all of it.
 * Maintains the sorted disjoint union of intervals covered by earlier routes. */
static heph_status mark_reachable(group_t *g) {
    if (g->nroutes == 0) return HEPH_OK;
    size_t bytes;
    if (!mul_size(g->nroutes, sizeof(span_t), &bytes)) return HEPH_E_NOMEM;
    span_t *cov = malloc(bytes);
    if (!cov) return HEPH_E_NOMEM;
    size_t ncov = 0;
    for (size_t i = 0; i < g->nroutes; i++) {
        route_t *r = &g->routes[i];
        int shadowed = 0;
        for (size_t c = 0; c < ncov; c++) {
            if (cov[c].lo <= r->lo && r->hi <= cov[c].hi) { shadowed = 1; break; }
            if (cov[c].lo > r->lo) break;
        }
        r->reachable = !shadowed;
        if (!shadowed) {
            /* Insert [r->lo, r->hi] into sorted disjoint cov[] and merge overlaps */
            size_t pos = 0;
            while (pos < ncov && cov[pos].hi < r->lo) pos++;
            double nlo = r->lo, nhi = r->hi;
            size_t end = pos;
            while (end < ncov && cov[end].lo <= nhi) {
                if (cov[end].lo < nlo) nlo = cov[end].lo;
                if (cov[end].hi > nhi) nhi = cov[end].hi;
                end++;
            }
            size_t tail = ncov - end;
            if (tail > 0) memmove(&cov[pos + 1], &cov[end], tail * sizeof *cov);
            cov[pos] = (span_t){nlo, nhi};
            ncov = pos + 1 + tail;
        }
    }
    free(cov);
    return HEPH_OK;
}

heph_status heph_open(const char *const *paths, size_t npaths, heph_set **out, size_t *failed) {
    heph_status st = HEPH_OK;
    heph_set *s = NULL;
    size_t bad = npaths;
    if (failed) *failed = npaths;
    if (!out) return HEPH_E_ARG;
    *out = NULL;
    if (!paths || npaths == 0) return HEPH_E_ARG;
    s = calloc(1, sizeof *s);
    if (!s) return HEPH_E_NOMEM;
    s->files = calloc(npaths, sizeof *s->files);
    if (!s->files) { st = HEPH_E_NOMEM; goto out; }
    s->nfiles = npaths;
    for (size_t i = 0; i < npaths; i++) s->files[i].fd = -1;
    for (size_t i = 0; i < npaths; i++) {
        if (!paths[i]) { st = HEPH_E_ARG; bad = i; goto out; }
        if ((st = open_file(paths[i], &s->files[i])) != HEPH_OK) { bad = i; goto out; }
        file_t *f = &s->files[i];
        for (size_t c = 0; c < f->nconsts; c++)
            for (size_t prev = 0; prev < i; prev++) {
                const double *v = file_constant(&s->files[prev], f->consts[c].key);
                if (v && *v != f->consts[c].value) { st = HEPH_E_FORMAT; bad = i; goto out; }
            }
        const double *em = file_constant(f, "EMRAT");
        if (em) {
            s->emrat = *em;
            s->has_emrat = 1;
        }
        for (size_t k = 0; k < f->nbodies; k++)
            if ((st = add_route(s, i, f, &f->bodies[k])) != HEPH_OK) { bad = i; goto out; }
    }
    for (size_t i = 0; i < s->ngroups; i++) {
        qsort(s->groups[i].routes, s->groups[i].nroutes, sizeof(route_t), route_cmp);
        if ((st = mark_reachable(&s->groups[i])) != HEPH_OK) goto out;
        for (size_t r = 0; r < s->groups[i].nroutes; r++)
            if (s->groups[i].routes[r].reachable) {
                s->groups[i].routes[r].body->counted = 1;
                s->groups[i].routes[r].file->pending++;
            }
    }
    /* files that can never serve a query (entirely shadowed) need no descriptor */
    for (size_t i = 0; i < s->nfiles; i++)
        if (s->files[i].pending == 0 && s->files[i].fd >= 0) {
            close(s->files[i].fd);
            s->files[i].fd = -1;
        }
    s->has_earth = find_group(s, "emb") && find_group(s, "moon") && s->has_emrat;
    *out = s;
    s = NULL;
out:
    if (failed && st != HEPH_OK) *failed = bad;
    heph_close(s);
    return st;
}

static int cmp_str(const void *a, const void *b) {
    return strcmp(*(const char *const *)a, *(const char *const *)b);
}

heph_status heph_open_dir(const char *dir, heph_set **out, char *failed_path, size_t failed_cap) {
    heph_status st = HEPH_OK;
    DIR *d = NULL;
    char **list = NULL;
    size_t n = 0, cap = 0;
    if (failed_path && failed_cap) failed_path[0] = '\0';
    if (!out) return HEPH_E_ARG;
    *out = NULL;
    if (!dir) return HEPH_E_ARG;
    d = opendir(dir);
    if (!d) { copy_trunc(failed_path, failed_cap, dir); return HEPH_E_IO; }
    size_t dlen = strlen(dir);
    struct dirent *e;
    while ((e = readdir(d)) != NULL) {
        size_t len = strlen(e->d_name);
        if (len < 6 || strcmp(e->d_name + len - 5, ".heph") != 0) continue;
        if (dlen > SIZE_MAX - len - 2) { st = HEPH_E_NOMEM; goto out; }
        size_t total = dlen + len + 2;
        char *p = malloc(total);
        if (!p) { st = HEPH_E_NOMEM; goto out; }
        snprintf(p, total, "%s/%s", dir, e->d_name);
        struct stat sb;
        if (stat(p, &sb) != 0 || !S_ISREG(sb.st_mode)) { free(p); continue; }  /* skip non-files */
        if (n == cap) {
            size_t nc = cap ? cap * 2 : 64, bytes;
            char **nl = NULL;
            if (mul_size(nc, sizeof *list, &bytes)) nl = realloc(list, bytes);
            if (!nl) { free(p); st = HEPH_E_NOMEM; goto out; }
            list = nl;
            cap = nc;
        }
        list[n++] = p;
    }
    if (n == 0) { st = HEPH_E_IO; copy_trunc(failed_path, failed_cap, dir); goto out; }
    qsort(list, n, sizeof *list, cmp_str);
    size_t badi = n;
    st = heph_open((const char *const *)list, n, out, &badi);
    if (st != HEPH_OK && badi < n) copy_trunc(failed_path, failed_cap, list[badi]);
out:
    if (d) closedir(d);
    for (size_t i = 0; i < n; i++) free(list[i]);
    free(list);
    return st;
}

const char *heph_strerror(heph_status st) {
    switch (st) {
    case HEPH_OK: return "ok";
    case HEPH_E_ARG: return "invalid argument";
    case HEPH_E_IO: return "file could not be opened or read";
    case HEPH_E_NOMEM: return "out of memory, or a body exceeds the size limits";
    case HEPH_E_FORMAT: return "not a valid .heph file (malformed or unsupported header)";
    case HEPH_E_CORRUPT: return "body data is corrupt (checksum, length, decoding or sanity check)";
    case HEPH_E_BODY: return "unknown body, centre or metadata";
    case HEPH_E_RANGE: return "date not covered by the loaded files";
    case HEPH_E_NOMOON: return "earth/moon need emb, moon and EMRAT (a planets file)";
    }
    return "unknown error";
}
