#ifndef _POSIX_C_SOURCE
#define _POSIX_C_SOURCE 200809L
#endif
#include <stdlib.h>
#ifndef FAIL_AT
#error FAIL_AT must be specified
#endif
static unsigned allocation_attempts;
static void *test_transfer_allocate(size_t n, size_t size) {
    ++allocation_attempts;
    if (allocation_attempts == FAIL_AT) return NULL;
    return calloc(n,size);
}
#define IDIOM_CUSTOM_TRANSFER_ALLOC(n,s) test_transfer_allocate((n),(s))
