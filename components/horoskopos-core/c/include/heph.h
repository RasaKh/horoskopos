/* SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
 *
 * heph — C reader for Horoskopos .heph ephemeris files (format HEPH2).
 *
 * A heph_set is built from any mix of .heph files (lite, core, 1000-year
 * tiles; planets, asteroids, centaurs). Each query is served by whichever
 * loaded file covers the requested date.
 *
 * Positions are geometric, in km, on ICRF axes. Times are TDB Julian dates.
 * Mars and beyond are planetary-system barycentres, as in JPL DE441.
 *
 * Thread safety: after heph_open*() returns, every query function may be
 * called concurrently on the same set. Per-body HEPH2 chunks are decoded lazily on first
 * use (serialized per file); afterwards reads are lock-free. heph_close()
 * must not race with queries.
 *
 * Resources: a loaded file keeps one read-only file descriptor open while it
 * still has bodies that may need decoding, so files replaced or deleted after
 * opening do not affect a set (decoding reads the file that was opened). The
 * descriptor is closed as soon as every body the file can serve is decoded,
 * immediately for files entirely shadowed by others, and at heph_close().
 */
#ifndef HEPH_H
#define HEPH_H

#include <stddef.h>

#ifdef __cplusplus
extern "C" {
#endif

#define HEPH_VERSION "0.4.0"

typedef enum heph_status {
    HEPH_OK = 0,
    HEPH_E_ARG,       /* invalid argument (NULL pointer, empty list, non-finite jd) */
    HEPH_E_IO,        /* file could not be opened or read                           */
    HEPH_E_NOMEM,     /* allocation failed, or a body exceeds the size limits       */
    HEPH_E_FORMAT,    /* not a .heph file, or its header is malformed/unsupported   */
    HEPH_E_CORRUPT,   /* body data fails CRC, length, decoding or sanity checks     */
    HEPH_E_BODY,      /* unknown body or centre name / no such metadata             */
    HEPH_E_RANGE,     /* date not covered by the loaded files                       */
    HEPH_E_NOMOON     /* "earth"/"moon" requested without emb+moon+EMRAT loaded     */
} heph_status;

typedef struct heph_set heph_set;

/* Open a set from `npaths` file paths. On success *out owns the set; on
 * failure *out is NULL and nothing is leaked. `failed_index`, if not NULL,
 * receives the index of the path that caused a failure (npaths if none). */
heph_status heph_open(const char *const *paths, size_t npaths, heph_set **out,
                      size_t *failed_index);

/* Open every regular file named *.heph in a directory (POSIX), in name
 * order; other entries (subdirectories, broken links, ...) are skipped. On
 * failure, if failed_path is not NULL, the offending file's path is copied
 * into it (truncated to failed_cap - 1 bytes, always NUL-terminated). */
heph_status heph_open_dir(const char *dir, heph_set **out, char *failed_path,
                          size_t failed_cap);

/* Release everything. NULL is accepted. */
void heph_close(heph_set *set);

/* Geometric position of `body` relative to `center` at TDB Julian date.
 * center: "ssb" (solar-system barycentre), "sun", "earth", or any body name
 * (the Moon relative to "earth" needs only the moon; everything else involving
 * the Earth needs emb, moon and EMRAT);
 * NULL means "ssb". Bodies: sun, moon, earth, emb, mercury, venus, mars,
 * jupiter, saturn, uranus, neptune, pluto, plus whatever extras are loaded. */
heph_status heph_position(heph_set *set, const char *body, double jd_tdb,
                          const char *center, double pos_km[3]);

/* Position and velocity (km/day). The velocity is a centred difference
 * (h = 1e-3 d) evaluated with the same slices as jd_tdb, i.e. the derivative
 * of one smooth polynomial: no spikes at slice/tile boundaries, and valid up
 * to the edge of coverage. */
heph_status heph_state(heph_set *set, const char *body, double jd_tdb, const char *center,
                       double pos_km[3], double vel_km_per_day[3]);

/* Overall [first, last] TDB JD for which `body` is available. May span gaps
 * (use heph_coverage_intervals). "earth" requires both emb and moon. */
heph_status heph_coverage(const heph_set *set, const char *body, double *jd_first,
                          double *jd_last);

/* Gap-aware coverage: merged intervals, sorted. Writes up to `cap` intervals
 * into lo[]/hi[] and the total number into *count (which may exceed cap).
 * For "earth", returns HEPH_E_NOMOON if emb/moon/EMRAT are not all loaded
 * and HEPH_E_RANGE if emb and moon have no overlapping coverage. */
heph_status heph_coverage_intervals(const heph_set *set, const char *body, double *lo,
                                    double *hi, size_t cap, size_t *count);

/* Numeric constant from the loaded headers ("EMRAT", "AU", "CLIGHT", "GMS",
 * ...). HEPH_E_BODY if no loaded file defines it. */
heph_status heph_constant(const heph_set *set, const char *name, double *value);

/* Predictability limits of chaos-limited small bodies (centaurs), if the
 * files record them: precise != 0 -> span within 1 arcminute, otherwise the
 * stored ("usable", 1 degree) span. HEPH_E_BODY if not recorded. */
heph_status heph_reliable_span(const heph_set *set, const char *body, int precise,
                               double *jd_first, double *jd_last);

/* Loaded body names (stable until heph_close). index < heph_body_count(). */
size_t heph_body_count(const heph_set *set);
const char *heph_body_name(const heph_set *set, size_t index);

/* Decode every body that can serve some date now (bodies entirely shadowed
 * by another loaded file are skipped). Optional. */
heph_status heph_preload(heph_set *set);

const char *heph_strerror(heph_status status);

#ifdef __cplusplus
}
#endif
#endif /* HEPH_H */
