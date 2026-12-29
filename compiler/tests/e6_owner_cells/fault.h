#ifndef _POSIX_C_SOURCE
#define _POSIX_C_SOURCE 200809L
#endif
#include <stdlib.h>
static unsigned reset_allocations;
static void *test_owner_replace_alloc(size_t n, size_t s) {
    if (++reset_allocations == FAIL_AT) return NULL;
    return calloc(n,s);
}
#define IDIOM_CUSTOM_REPLACE_ALLOC(n,s) test_owner_replace_alloc((n),(s))
