/* heph_query: print positions for TDB JDs read from stdin, one per line.
 *   heph_query (-d DIR | FILE...) -b BODY [-c CENTER] [-v]
 * Output per input line: "jd x y z [vx vy vz]" (km, km/day), or
 * "jd ERROR message"; malformed input lines yield "INPUT_ERROR line N". */
#define _POSIX_C_SOURCE 200809L
#include "heph.h"

#include <ctype.h>
#include <errno.h>
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static void usage(void) {
    fprintf(stderr, "usage: heph_query (-d DIR | [--] FILE...) -b BODY [-c CENTER] [-v] < jds\n");
}

/* Whole line must be one finite number, surrounded only by whitespace. */
static int parse_line(const char *line, double *out) {
    char *end;
    errno = 0;
    double v = strtod(line, &end);
    if (end == line || errno == ERANGE || !isfinite(v)) return 0;
    while (*end && isspace((unsigned char)*end)) end++;
    if (*end) return 0;
    *out = v;
    return 1;
}

int main(int argc, char **argv) {
    const char *dir = NULL, *body = NULL, *center = "ssb";
    const char **files = calloc((size_t)argc, sizeof *files);
    size_t nf = 0;
    int vel = 0, rc = 2;
    heph_set *s = NULL;
    char *line = NULL;
    size_t cap = 0;
    if (!files) return 2;
    int opts = 1;
    for (int i = 1; i < argc; i++) {
        if (opts && !strcmp(argv[i], "--")) { opts = 0; continue; }   /* end of options */
        if (!opts) { files[nf++] = argv[i]; continue; }
        int need = !strcmp(argv[i], "-d") || !strcmp(argv[i], "-b") || !strcmp(argv[i], "-c");
        if (need && i + 1 >= argc) {
            fprintf(stderr, "option %s needs a value\n", argv[i]);
            usage();
            goto out;
        }
        if (!strcmp(argv[i], "-d")) dir = argv[++i];
        else if (!strcmp(argv[i], "-b")) body = argv[++i];
        else if (!strcmp(argv[i], "-c")) center = argv[++i];
        else if (!strcmp(argv[i], "-v")) vel = 1;
        else if (argv[i][0] == '-') { fprintf(stderr, "unknown option %s\n", argv[i]); usage(); goto out; }
        else files[nf++] = argv[i];
    }
    if (!body || (!dir && nf == 0) || (dir && nf)) { usage(); goto out; }
    char failed[512] = "";
    size_t badi = 0;
    heph_status st = dir ? heph_open_dir(dir, &s, failed, sizeof failed)
                         : heph_open(files, nf, &s, &badi);
    if (st != HEPH_OK) {
        fprintf(stderr, "open: %s (%s)\n", heph_strerror(st), dir ? failed : files[badi < nf ? badi : 0]);
        goto out;
    }
    long lineno = 0;
    ssize_t len;
    while ((len = getline(&line, &cap, stdin)) != -1) {
        lineno++;
        double jd;
        if (len == 0 || strspn(line, " \t\r\n") == (size_t)len) continue;   /* blank */
        if (memchr(line, '\0', (size_t)len) != NULL || !parse_line(line, &jd)) {
            printf("INPUT_ERROR line %ld\n", lineno);
            continue;
        }
        double p[3], v[3];
        st = vel ? heph_state(s, body, jd, center, p, v) : heph_position(s, body, jd, center, p);
        if (st != HEPH_OK) printf("%.17g ERROR %s\n", jd, heph_strerror(st));
        else if (vel) printf("%.17g %.17g %.17g %.17g %.17g %.17g %.17g\n", jd, p[0], p[1], p[2], v[0], v[1], v[2]);
        else printf("%.17g %.17g %.17g %.17g\n", jd, p[0], p[1], p[2]);
    }
    rc = ferror(stdin) ? 1 : 0;
out:
    free(line);
    heph_close(s);
    free(files);
    return rc;
}
