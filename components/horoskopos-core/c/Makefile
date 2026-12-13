CC      ?= cc
CFLAGS  ?= -O2
WARN     = -std=c11 -Wall -Wextra -Wpedantic -Wconversion -Wshadow -Wstrict-prototypes \
           -Wmissing-prototypes -Wcast-qual -Wvla -Wnull-dereference -Werror
TWARN    = -std=c11 -Wall -Wextra -Werror
LIBS     = -llzma -lm -pthread
SAN      = -O1 -g -fsanitize=address,undefined -fno-omit-frame-pointer -fno-sanitize-recover=all
TSAN     = -O1 -g -fsanitize=thread -fno-omit-frame-pointer
HDRS     = include/heph.h third_party/jsmn.h

all: libheph.a heph_query

heph.o: src/heph.c $(HDRS)
	$(CC) $(CFLAGS) -fPIC $(WARN) -Iinclude -c $< -o $@

libheph.a: heph.o
	ar rcs $@ $<

heph_query: tools/heph_query.c libheph.a include/heph.h
	$(CC) $(CFLAGS) $(TWARN) -Iinclude $< libheph.a $(LIBS) -o $@

# sanitizer builds (library compiled with full WARN and sanitizers)
san/heph.o: src/heph.c $(HDRS)
	@mkdir -p san
	$(CC) $(SAN) $(WARN) -Iinclude -c $< -o $@

tsan/heph.o: src/heph.c $(HDRS)
	@mkdir -p tsan
	$(CC) $(TSAN) $(WARN) -Iinclude -c $< -o $@

san/%: tools/%.c san/heph.o include/heph.h
	@mkdir -p san
	$(CC) $(SAN) $(WARN) -Iinclude $< san/heph.o $(LIBS) -o $@

san/test_threads: tests/test_threads.c san/heph.o include/heph.h
	@mkdir -p san
	$(CC) $(SAN) $(TWARN) -Iinclude $< san/heph.o $(LIBS) -o $@

tsan/test_threads: tests/test_threads.c tsan/heph.o include/heph.h
	@mkdir -p tsan
	$(CC) $(TSAN) $(TWARN) -Iinclude $< tsan/heph.o $(LIBS) -o $@

san/fuzz_one: tests/fuzz_one.c san/heph.o include/heph.h
	@mkdir -p san
	$(CC) $(SAN) $(TWARN) -Iinclude $< san/heph.o $(LIBS) -o $@

valgrind/%: tools/%.c src/heph.c $(HDRS)
	@mkdir -p valgrind
	$(CC) -O0 -g $(TWARN) -Iinclude tools/$*.c src/heph.c $(LIBS) -o $@

bench: tests/bench.c libheph.a include/heph.h
	$(CC) $(CFLAGS) $(TWARN) -Iinclude $< libheph.a $(LIBS) -o $@

clean:
	rm -rf *.o *.a heph_query bench san tsan valgrind

.PHONY: all clean
