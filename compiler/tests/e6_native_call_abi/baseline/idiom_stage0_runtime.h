#ifndef IDIOM_STAGE0_RUNTIME_H
#define IDIOM_STAGE0_RUNTIME_H
/* Standalone, portable C99 runtime for Python Stage 0; no historical code copied. */
/* POSIX runtime operations; this header precedes generated system includes. */
#ifndef _POSIX_C_SOURCE
#define _POSIX_C_SOURCE 200809L
#endif
#include <errno.h>
#include <spawn.h>
#include <sys/wait.h>
#include <time.h>
#include <stdint.h>
#include <inttypes.h>
#include <stdbool.h>
#include <stddef.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <limits.h>
#include <setjmp.h>
#include <pthread.h>
#include <signal.h>

typedef struct idiom_heap_node { void *ptr; struct idiom_heap_node *next; unsigned char live; size_t bytes; } idiom_heap_node;
/* E5C foundation: one lazily bound execution context per POSIX thread.
 * No managed object, root, handler or resource ticket may be transferred
 * between contexts. The compiler still generates a single-threaded program. */
struct idiom_gc_root_node;
struct idiom_issue_frame;
struct idiom_resource;
struct idiom_lang_task_control;
struct idiom_runtime_context {
    idiom_heap_node *heap;
    size_t pending_bytes, pending_objects;
    struct idiom_gc_root_node *roots, *temps;
    idiom_heap_node **index;
    size_t mask;
    void *issue_box;
    size_t issue_box_size;
    void (*issue_box_trace)(const void *);
    struct idiom_issue_frame *issue_top;
    const char *issue_name;
    char *issue_message;
    int argc;
    char **argv;
    const char *test_selection;
    struct idiom_resource *resources;
    struct idiom_lang_task_control *task_control;
};
static pthread_key_t idiom_context_key;
static pthread_once_t idiom_context_once = PTHREAD_ONCE_INIT;
static void idiom_context_dispose(void *opaque);
static void idiom_context_key_init(void) {
    if (pthread_key_create(&idiom_context_key, idiom_context_dispose)) abort();
}
static struct idiom_runtime_context *idiom_context_current(void) {
    if (pthread_once(&idiom_context_once, idiom_context_key_init)) abort();
    struct idiom_runtime_context *ctx = pthread_getspecific(idiom_context_key);
    if (!ctx) {
        ctx = calloc(1, sizeof(*ctx));
        if (!ctx) abort();
        if (pthread_setspecific(idiom_context_key, ctx)) { free(ctx); abort(); }
    }
    return ctx;
}
#define idiom_heap (idiom_context_current()->heap)
#define idiom_gc_pending_bytes (idiom_context_current()->pending_bytes)
#define idiom_gc_pending_objects (idiom_context_current()->pending_objects)
#define idiom_gc_roots (idiom_context_current()->roots)
#define idiom_gc_temps (idiom_context_current()->temps)
#define idiom_gc_index (idiom_context_current()->index)
#define idiom_gc_mask (idiom_context_current()->mask)
#define idiom_issue_box (idiom_context_current()->issue_box)
#define idiom_issue_box_size (idiom_context_current()->issue_box_size)
#define idiom_issue_box_trace (idiom_context_current()->issue_box_trace)
#define idiom_issue_top (idiom_context_current()->issue_top)
#define idiom_issue_name (idiom_context_current()->issue_name)
#define idiom_issue_message (idiom_context_current()->issue_message)
#define idiom_argc (idiom_context_current()->argc)
#define idiom_argv (idiom_context_current()->argv)
#define idiom_test_selection (idiom_context_current()->test_selection)

static void idiom_gc_charge(size_t bytes) {
    if (SIZE_MAX - idiom_gc_pending_bytes < bytes) idiom_gc_pending_bytes = SIZE_MAX;
    else idiom_gc_pending_bytes += bytes;
    if (idiom_gc_pending_objects < SIZE_MAX) ++idiom_gc_pending_objects;
}

static void idiom_panic(const char *reason) {
    fprintf(stderr, "IDIOM-RUNTIME-ERROR: %s\n", reason);
    exit(70);
}
static void *idiom_alloc(size_t bytes) {
    void *p = malloc(bytes ? bytes : 1);
    if (!p) idiom_panic("out of memory");
    idiom_heap_node *node = malloc(sizeof(*node));
    if (!node) { free(p); idiom_panic("out of memory"); }
    node->ptr = p; node->live = 0; node->bytes = bytes ? bytes : 1; node->next = idiom_heap; idiom_heap = node;
    idiom_gc_charge(node->bytes);
    return p;
}
static void *idiom_resize(void *ptr, size_t bytes) {
    for (idiom_heap_node *n = idiom_heap; n; n = n->next) {
        if (n->ptr == ptr) {
            void *p = realloc(ptr, bytes ? bytes : 1);
            if (!p) idiom_panic("out of memory");
            n->ptr = p;
            size_t current = bytes ? bytes : 1;
            if (current > n->bytes) idiom_gc_charge(current - n->bytes);
            n->bytes = current;
            return p;
        }
    }
    idiom_panic("invalid resize");
    return NULL;
}
/* Remove a tracked heap allocation immediately. Unlike cleanup-at-exit, this
   is safe for uniquely owned text-buffer backing storage only. */
static void idiom_free_owned(void *ptr) {
    if (!ptr) return;
    idiom_heap_node **current = &idiom_heap;
    while (*current) {
        idiom_heap_node *item = *current;
        if (item->ptr == ptr) {
            *current = item->next;
            free(item->ptr);
            free(item);
            return;
        }
        current = &item->next;
    }
    idiom_panic("invalid owned free");
}
/* S0.5C: explicit safe-point tracing for the bounded, non-cyclic Stage 0
   value graph. Root scopes describe live C stack values; expression temporaries
   are copied into separate roots so no pointer to an expired C block is kept.
   The collector never scans arbitrary C memory or guesses pointer ownership. */
typedef void (*idiom_trace_callback)(const void *);
typedef struct idiom_gc_root_node {
    const void *slot;
    idiom_trace_callback trace;
    struct idiom_gc_root_node *next;
    unsigned char *snapshot;
} idiom_gc_root_node;

static idiom_gc_root_node *idiom_gc_root_mark(void) { return idiom_gc_roots; }
static idiom_gc_root_node *idiom_gc_temp_mark(void) { return idiom_gc_temps; }
static void idiom_gc_root(void *slot, idiom_trace_callback trace) {
    idiom_gc_root_node *n = malloc(sizeof(*n));
    if (!n) idiom_panic("out of memory");
    n->slot = slot; n->trace = trace; n->snapshot = NULL;
    n->next = idiom_gc_roots; idiom_gc_roots = n;
}
static void idiom_gc_hold(const void *slot, size_t size, idiom_trace_callback trace) {
    idiom_gc_root_node *n = malloc(sizeof(*n));
    if (!n) idiom_panic("out of memory");
    n->snapshot = malloc(size ? size : 1);
    if (!n->snapshot) { free(n); idiom_panic("out of memory"); }
    memcpy(n->snapshot, slot, size);
    n->slot = n->snapshot; n->trace = trace;
    n->next = idiom_gc_temps; idiom_gc_temps = n;
}
static void idiom_gc_root_restore(idiom_gc_root_node *mark) {
    while (idiom_gc_roots != mark) {
        if (!idiom_gc_roots) idiom_panic("invalid GC root scope");
        idiom_gc_root_node *n = idiom_gc_roots;
        idiom_gc_roots = n->next;
        free(n);
    }
}
static void idiom_gc_temp_restore(idiom_gc_root_node *mark) {
    while (idiom_gc_temps != mark) {
        if (!idiom_gc_temps) idiom_panic("invalid GC temporary scope");
        idiom_gc_root_node *n = idiom_gc_temps;
        idiom_gc_temps = n->next;
        free(n->snapshot);
        free(n);
    }
}
/* Trace only allocations registered with idiom_alloc. String literals, argv
   storage, and NULL are valid external pointers and deliberately ignored. */
/* Per-collection optional open-addressed pointer index. It is allocated only
   while tracing, never retained as a second global heap lifetime. If calloc
   fails under memory pressure, the correct slower linear scan still works. */
static size_t idiom_gc_slot(const void *ptr) {
    uintptr_t h = (uintptr_t)ptr >> 4;
    h ^= h >> 16;
    return (size_t)h & idiom_gc_mask;
}
static bool idiom_gc_mark_ptr(const void *ptr) {
    if (!ptr) return false;
    if (idiom_gc_index) {
        size_t i = idiom_gc_slot(ptr);
        while (idiom_gc_index[i]) {
            idiom_heap_node *n = idiom_gc_index[i];
            if (n->ptr == ptr) {
                bool newly_marked = !n->live;
                n->live = 1;
                return newly_marked;
            }
            i = (i + 1) & idiom_gc_mask;
        }
        return false;
    }
    for (idiom_heap_node *n = idiom_heap; n; n = n->next) {
        if (n->ptr == ptr) {
            bool newly_marked = !n->live;
            n->live = 1;
            return newly_marked;
        }
    }
    return false;
}
/* Root slot is the managed cell address, not a pointer-valued payload. */
static void idiom_gc_trace_storage_cell(const void *slot) { (void)idiom_gc_mark_ptr(slot); }
static void idiom_gc_trace_string(const void *slot) {
    idiom_gc_mark_ptr(*(const char *const *)slot);
}
static void idiom_gc_trace_buffer(const void *slot);
static void idiom_gc_trace_list_int(const void *slot);
static void idiom_gc_trace_list_str(const void *slot);
/* A pending aggregate issue survives restoration of every stack root. */
static void idiom_gc_collect(void) {
    idiom_gc_pending_bytes = 0;
    idiom_gc_pending_objects = 0;
    size_t heap_count = 0;
    for (idiom_heap_node *n = idiom_heap; n; n = n->next) {
        n->live = 0;
        if (heap_count < SIZE_MAX) ++heap_count;
    }
    size_t cap = 16;
    while (heap_count >= cap / 2 && cap <= SIZE_MAX / 2) cap *= 2;
    if (heap_count && heap_count < cap / 2 && cap <= SIZE_MAX / sizeof(*idiom_gc_index)) {
        idiom_gc_index = calloc(cap, sizeof(*idiom_gc_index));
        if (idiom_gc_index) {
            idiom_gc_mask = cap - 1;
            for (idiom_heap_node *n = idiom_heap; n; n = n->next) {
                size_t i = idiom_gc_slot(n->ptr);
                while (idiom_gc_index[i]) i = (i + 1) & idiom_gc_mask;
                idiom_gc_index[i] = n;
            }
        }
    }
    for (idiom_gc_root_node *n = idiom_gc_roots; n; n = n->next) n->trace(n->slot);
    for (idiom_gc_root_node *n = idiom_gc_temps; n; n = n->next) n->trace(n->slot);
    if (idiom_issue_box) {
        idiom_gc_mark_ptr(idiom_issue_box);
        idiom_issue_box_trace(idiom_issue_box);
    }
    free(idiom_gc_index);
    idiom_gc_index = NULL;
    idiom_gc_mask = 0;
    idiom_heap_node **cursor = &idiom_heap;
    while (*cursor) {
        idiom_heap_node *n = *cursor;
        if (n->live) { cursor = &n->next; continue; }
        *cursor = n->next;
        free(n->ptr);
        free(n);
    }
}
/* Amortized tracing, without changes to the static root/lifetime model. */
static void idiom_gc_maybe_collect(void) {
    if (idiom_gc_pending_bytes >= (size_t)1048576 || idiom_gc_pending_objects >= (size_t)128)
        idiom_gc_collect();
}
/* Resource stack: callbacks never allocate managed values, throw or access
 * another context. Resources are destroyed LIFO at an exception boundary,
 * on normal exit from that boundary, or on context destruction. */
struct idiom_resource {
    struct idiom_resource *next;
    void (*dispose)(void *);
    void *value;
};
static void idiom_resources_restore(struct idiom_runtime_context *ctx, struct idiom_resource *mark) {
    while (ctx->resources != mark) {
        struct idiom_resource *r = ctx->resources;
        if (!r) abort();
        ctx->resources = r->next;
        r->dispose(r->value);
        free(r);
    }
}
/* E4B synchronous exceptions. The handler lives on the C heap, not in an
 * automatic object whose value could become indeterminate after longjmp.
 * Pending message storage is independent of the GC until recovery copies it. */
struct idiom_issue_frame {
    jmp_buf env;
    idiom_gc_root_node *roots, *temps;
    struct idiom_issue_frame *previous;
    struct idiom_resource *resources;
};
/* Destructors receive the actual context; POSIX has already cleared TLS. */
static void idiom_context_dispose(void *opaque) {
    struct idiom_runtime_context *ctx = opaque;
    if (!ctx) return;
    idiom_resources_restore(ctx, NULL);
    while (ctx->issue_top) { struct idiom_issue_frame *f = ctx->issue_top; ctx->issue_top = f->previous; free(f); }
    while (ctx->roots) { idiom_gc_root_node *r = ctx->roots; ctx->roots = r->next; free(r); }
    while (ctx->temps) { idiom_gc_root_node *r = ctx->temps; ctx->temps = r->next; free(r->snapshot); free(r); }
    while (ctx->heap) { idiom_heap_node *n = ctx->heap; ctx->heap = n->next; free(n->ptr); free(n); }
    free(ctx->index); free(ctx->issue_message); free(ctx);
}
static void idiom_cleanup(void) {
    struct idiom_runtime_context *ctx = idiom_context_current();
    if (pthread_setspecific(idiom_context_key, NULL)) abort();
    idiom_context_dispose(ctx);
}
static void idiom_issue_push(void) {
    struct idiom_issue_frame *f = malloc(sizeof(*f));
    if (!f) idiom_panic("out of memory");
    f->roots = idiom_gc_root_mark(); f->temps = idiom_gc_temp_mark();
    f->resources = idiom_context_current()->resources;
    f->previous = idiom_issue_top; idiom_issue_top = f;
}
static jmp_buf *idiom_issue_env(void) {
    if (!idiom_issue_top) idiom_panic("missing issue handler");
    return &idiom_issue_top->env;
}
static void idiom_issue_pop(void) {
    if (!idiom_issue_top) idiom_panic("missing issue handler");
    struct idiom_issue_frame *f = idiom_issue_top;
    idiom_resources_restore(idiom_context_current(), f->resources);
    idiom_issue_top = f->previous; free(f);
}
static void *idiom_issue_mark(void) { return idiom_issue_top; }
static void idiom_issue_restore(void *mark) {
    while (idiom_issue_top != mark) {
        if (!idiom_issue_top) idiom_panic("invalid issue frame mark");
        idiom_issue_pop();
    }
}
static void idiom_issue_transfer(void) {
    if (!idiom_issue_top) {
        fprintf(stderr, "IDIOM-UNHANDLED-ISSUE: %s: %s\n", idiom_issue_name, idiom_issue_message ? idiom_issue_message : "<aggregate payload>");
        free(idiom_issue_message); idiom_issue_message = NULL; idiom_issue_name = NULL;
        idiom_cleanup(); exit(70);
    }
    idiom_resources_restore(idiom_context_current(), idiom_issue_top->resources);
    idiom_gc_root_restore(idiom_issue_top->roots);
    idiom_gc_temp_restore(idiom_issue_top->temps);
    longjmp(idiom_issue_top->env, 1);
}
static void idiom_issue_raise(const char *name, const char *message) {
    size_t n = strlen(message);
    char *copy = malloc(n + 1);
    if (!copy) idiom_panic("out of memory");
    memcpy(copy, message, n + 1);
    idiom_issue_box = NULL; idiom_issue_box_size = 0; idiom_issue_box_trace = NULL;
    free(idiom_issue_message); idiom_issue_message = copy; idiom_issue_name = name;
    idiom_issue_transfer();
}
static const char *idiom_issue_take(const char *expected) {
    if (!idiom_issue_name) idiom_panic("missing pending issue");
    idiom_issue_pop();
    if (strcmp(expected, idiom_issue_name)) idiom_issue_transfer();
    if (!idiom_issue_message || idiom_issue_box) idiom_panic("invalid scalar issue payload");
    size_t n = strlen(idiom_issue_message);
    char *copy = idiom_alloc(n + 1);
    memcpy(copy, idiom_issue_message, n + 1);
    free(idiom_issue_message); idiom_issue_message = NULL; idiom_issue_name = NULL;
    return copy;
}
/* E4D: traced, GC-managed box for a value with no surviving stack root.
 * The compiler's value-copy rules govern ownership of the recovered list. */
static void idiom_issue_raise_box(const char *name, const void *value, size_t size, idiom_trace_callback trace) {
    if (!size || !trace) idiom_panic("invalid aggregate issue payload");
    void *box = idiom_alloc(size);
    memcpy(box, value, size);
    free(idiom_issue_message); idiom_issue_message = NULL;
    idiom_issue_name = name; idiom_issue_box = box;
    idiom_issue_box_size = size; idiom_issue_box_trace = trace;
    idiom_issue_transfer();
}
static void *idiom_issue_take_box(const char *expected, size_t size) {
    if (!idiom_issue_name) idiom_panic("missing pending issue");
    idiom_issue_pop();
    if (strcmp(expected, idiom_issue_name)) idiom_issue_transfer();
    if (!idiom_issue_box || idiom_issue_box_size != size) idiom_panic("invalid aggregate issue payload");
    void *result = idiom_issue_box;
    idiom_issue_box = NULL; idiom_issue_box_size = 0; idiom_issue_box_trace = NULL; idiom_issue_name = NULL;
    return result;
}
/* E4C: scalar payloads have a canonical lossless textual transport. */
static bool idiom_issue_matches(const char *name) {
    return idiom_issue_name && strcmp(name, idiom_issue_name) == 0;
}
static void idiom_issue_raise_int(const char *name, int64_t value) {
    char b[32]; (void)snprintf(b, sizeof b, "%" PRId64, value);
    idiom_issue_raise(name, b);
}
static void idiom_issue_raise_bool(const char *name, bool value) {
    idiom_issue_raise(name, value ? "true" : "false");
}
static int64_t idiom_issue_take_int(const char *name) {
    const char *s = idiom_issue_take(name);
    char *end = NULL; intmax_t n = strtoimax(s, &end, 10);
    if (end == s || *end || n < INT64_MIN || n > INT64_MAX) idiom_panic("invalid integer issue payload");
    return (int64_t)n;
}
static bool idiom_issue_take_bool(const char *name) {
    const char *s = idiom_issue_take(name);
    if (!strcmp(s, "true")) return true;
    if (!strcmp(s, "false")) return false;
    idiom_panic("invalid boolean issue payload"); return false;
}

static int64_t idiom_checked_size(size_t n) {
    if (n > INT64_MAX) idiom_panic("length overflow");
    return (int64_t)n;
}
static int64_t idiom_add(int64_t x, int64_t y) {
    if ((y > 0 && x > INT64_MAX - y) || (y < 0 && x < INT64_MIN - y)) idiom_panic("integer overflow");
    return x + y;
}
static int64_t idiom_sub(int64_t x, int64_t y) {
    if ((y < 0 && x > INT64_MAX + y) || (y > 0 && x < INT64_MIN + y)) idiom_panic("integer overflow");
    return x - y;
}
static int64_t idiom_neg(int64_t x) {
    if (x == INT64_MIN) idiom_panic("integer overflow");
    return -x;
}
static int64_t idiom_mul(int64_t x, int64_t y) {
    if (x == 0 || y == 0) return 0;
    if ((x == -1 && y == INT64_MIN) || (y == -1 && x == INT64_MIN)) idiom_panic("integer overflow");
    if ((x > 0 && y > 0 && x > INT64_MAX / y) ||
        (x > 0 && y < 0 && y < INT64_MIN / x) ||
        (x < 0 && y > 0 && x < INT64_MIN / y) ||
        (x < 0 && y < 0 && x < INT64_MAX / y)) idiom_panic("integer overflow");
    return x * y;
}
static int64_t idiom_div(int64_t x, int64_t y) {
    if (!y) idiom_panic("division by zero");
    if (x == INT64_MIN && y == -1) idiom_panic("integer overflow");
    return x / y;
}
static int64_t idiom_mod(int64_t x, int64_t y) {
    if (!y) idiom_panic("division by zero");
    if (x == INT64_MIN && y == -1) idiom_panic("integer overflow");
    return x % y;
}
/* Complete signed-64 decimal formatting including INT64_MIN. */
static const char *idiom_text_from_integer(int64_t value) {
    char digits[32];
    int len = snprintf(digits, sizeof(digits), "%" PRId64, value);
    if (len < 0 || (size_t)len >= sizeof(digits)) idiom_panic("integer formatting failed");
    char *result = idiom_alloc((size_t)len + 1);
    memcpy(result, digits, (size_t)len + 1);
    return result;
}
static int64_t idiom_strlen(const char *s) { return idiom_checked_size(strlen(s)); }
static int64_t idiom_byte(const char *s, int64_t offset) {
    size_t len = strlen(s);
    if (offset < 0 || (uint64_t)offset >= (uint64_t)len) idiom_panic("string index out of bounds");
    return (unsigned char)s[(size_t)offset];
}
static bool idiom_valid_utf8(const unsigned char *p, size_t len);
static const char *idiom_slice(const char *s, int64_t start, int64_t count) {
    size_t len = strlen(s);
    if (start < 0 || count < 0 || (uint64_t)start > len || (uint64_t)count > len - (size_t)start)
        idiom_panic("string slice out of bounds");
    size_t n = (size_t)count;
    char *copy = idiom_alloc(n + 1);
    memcpy(copy, s + (size_t)start, n);
    copy[n] = 0;
    if (!idiom_valid_utf8((const unsigned char *)copy, n)) idiom_panic("invalid UTF-8 slice");
    return copy;
}
static void idiom_show_int(int64_t x) { printf("%" PRId64 "\n", x); }
static void idiom_show_bool(bool x) { puts(x ? "true" : "false"); }
static void idiom_show_string(const char *x) { puts(x); }

typedef struct { int64_t *data; size_t len; size_t cap; } idiom_list_int;
typedef struct { const char **data; size_t len; size_t cap; } idiom_list_str;
static idiom_list_int idiom_list_int_empty(void) { idiom_list_int s = {0}; return s; }
static idiom_list_str idiom_list_str_empty(void) { idiom_list_str s = {0}; return s; }
static void idiom_list_int_append(idiom_list_int *s, int64_t item) {
    if (s->len == s->cap) {
        size_t cap = s->cap ? s->cap * 2 : 4;
        if (cap < s->cap || cap > SIZE_MAX / sizeof(int64_t)) idiom_panic("list size overflow");
        s->data = s->data ? idiom_resize(s->data, cap * sizeof(int64_t)) : idiom_alloc(cap * sizeof(int64_t));
        s->cap = cap;
    }
    s->data[s->len++] = item;
}
static void idiom_list_str_append(idiom_list_str *s, const char *item) {
    if (s->len == s->cap) {
        size_t cap = s->cap ? s->cap * 2 : 4;
        if (cap < s->cap || cap > SIZE_MAX / sizeof(const char *)) idiom_panic("list size overflow");
        s->data = s->data ? idiom_resize(s->data, cap * sizeof(const char *)) : idiom_alloc(cap * sizeof(const char *));
        s->cap = cap;
    }
    s->data[s->len++] = item;
}
static idiom_list_int idiom_list_int_single(int64_t x) {
    idiom_list_int s = idiom_list_int_empty(); idiom_list_int_append(&s, x); return s;
}
static idiom_list_str idiom_list_str_single(const char *x) {
    idiom_list_str s = idiom_list_str_empty(); idiom_list_str_append(&s, x); return s;
}
static idiom_list_int idiom_list_int_copy(idiom_list_int src) {
    idiom_list_int s = idiom_list_int_empty();
    if (src.len) {
        if (src.len > SIZE_MAX / sizeof(int64_t)) idiom_panic("list size overflow");
        s.data = idiom_alloc(src.len * sizeof(int64_t));
        memcpy(s.data, src.data, src.len * sizeof(int64_t)); s.len = s.cap = src.len;
    }
    return s;
}
static idiom_list_str idiom_list_str_copy(idiom_list_str src) {
    idiom_list_str s = idiom_list_str_empty();
    if (src.len) {
        if (src.len > SIZE_MAX / sizeof(const char *)) idiom_panic("list size overflow");
        s.data = idiom_alloc(src.len * sizeof(const char *));
        memcpy(s.data, src.data, src.len * sizeof(const char *)); s.len = s.cap = src.len;
    }
    return s;
}
static size_t idiom_check_index(int64_t index, size_t length) {
    if (index < 0 || (uint64_t)index >= (uint64_t)length) idiom_panic("list index out of bounds");
    return (size_t)index;
}
static void idiom_gc_trace_list_int(const void *slot) {
    const idiom_list_int *l = slot; idiom_gc_mark_ptr(l->data);
}
static void idiom_gc_trace_list_str(const void *slot) {
    const idiom_list_str *l = slot;
    idiom_gc_mark_ptr(l->data);
    for (size_t i = 0; i < l->len; ++i) idiom_gc_mark_ptr(l->data[i]);
}
static int64_t idiom_list_int_get(idiom_list_int s, int64_t index) { return s.data[idiom_check_index(index, s.len)]; }
static const char *idiom_list_str_get(idiom_list_str s, int64_t index) { return s.data[idiom_check_index(index, s.len)]; }
static void idiom_list_int_set(idiom_list_int *s, int64_t index, int64_t value) { s->data[idiom_check_index(index, s->len)] = value; }
static void idiom_list_str_set(idiom_list_str *s, int64_t index, const char *value) { s->data[idiom_check_index(index, s->len)] = value; }
/* S0.3: deterministic source-file I/O and Stage-1-friendly growable text buffers.
   Strings remain NUL-terminated UTF-8; binary bytes and NUL are intentionally unsupported.
   Runtime failures are process exit 70 with a deterministic diagnostic. */
#define IDIOM_MAX_FILE_BYTES ((size_t)64 * 1024 * 1024)
typedef struct { char *data; size_t len; size_t cap; } idiom_text_buffer;

static bool idiom_valid_utf8(const unsigned char *p, size_t len) {
    size_t i = 0;
    while (i < len) {
        unsigned char c = p[i];
        if (c < 128) { if (!c) return false; ++i; continue; }
        unsigned need; unsigned min2 = 128, max2 = 191;
        if (c >= 194 && c <= 223) need = 1;
        else if (c == 224) { need = 2; min2 = 160; }
        else if (c >= 225 && c <= 236) need = 2;
        else if (c == 237) { need = 2; max2 = 159; }
        else if (c >= 238 && c <= 239) need = 2;
        else if (c == 240) { need = 3; min2 = 144; }
        else if (c >= 241 && c <= 243) need = 3;
        else if (c == 244) { need = 3; max2 = 143; }
        else return false;
        if (need > len - i - 1) return false;
        if (p[i+1] < min2 || p[i+1] > max2) return false;
        for (unsigned j = 2; j <= need; ++j)
            if (p[i+j] < 128 || p[i+j] > 191) return false;
        i += (size_t)need + 1;
    }
    return true;
}
static void idiom_set_arguments(int argc, char **argv) {
    idiom_argc = argc - 1;
    idiom_argv = argv + 1;
    idiom_test_selection = NULL;
}
static bool idiom_test_selected(const char *label) {
    if (idiom_argc == 2 && !strcmp(idiom_argv[0], "--idiom-test-select")) {
        idiom_test_selection = idiom_argv[1]; idiom_argc = 0;
    }
    return !idiom_test_selection || strcmp(idiom_test_selection, label) == 0;
}
static int64_t idiom_argument_count(void) { return (int64_t)idiom_argc; }
static const char *idiom_argument(int64_t at) {
    if (at < 0 || at >= (int64_t)idiom_argc) idiom_panic("argument index out of bounds");
    const char *s = idiom_argv[(size_t)at];
    if (!idiom_valid_utf8((const unsigned char *)s, strlen(s))) idiom_panic("invalid UTF-8 in argument");
    return s;
}
/* Synchronous POSIX subprocess; exact executable path, no shell or PATH search.
 * Spawn failure is distinct from a child intentionally exiting 127. */
extern char **environ;
/* Native development API, not yet a language-level handle type. A ticket is
 * globally unique and can only be looked up in its originating context.
 * Completed entries remain as inert stack nodes until their scope exits,
 * so saved resource marks cannot become dangling. Child PIDs are exclusively
 * owned by this API; no external waitpid or SIGCHLD reaper is supported. */
struct idiom_process_resource { uint64_t ticket; pid_t pid; };
static pthread_mutex_t idiom_ticket_lock = PTHREAD_MUTEX_INITIALIZER;
static uint64_t idiom_ticket_next = 1;
static uint64_t idiom_ticket_new(void) {
    if (pthread_mutex_lock(&idiom_ticket_lock)) abort();
    uint64_t t = idiom_ticket_next;
    if (!t || t == UINT64_MAX) abort();
    ++idiom_ticket_next;
    if (pthread_mutex_unlock(&idiom_ticket_lock)) abort();
    return t;
}
static pid_t idiom_wait_retry(pid_t pid, int *status, int options) {
    pid_t got;
    do { got = waitpid(pid, status, options); } while (got < 0 && errno == EINTR);
    return got;
}
/* Cancellation is for the direct child, not a process tree. Always reap.
 * Non-throwing cleanup: unexpected OS failure cannot safely be ignored. */
static int idiom_process_reap(struct idiom_process_resource *p, bool cancel, int *status) {
    if (p->pid <= 0) return EINVAL;
    pid_t got = idiom_wait_retry(p->pid, status, cancel ? WNOHANG : 0);
    if (cancel && got == 0) {
        if (kill(p->pid, SIGKILL) && errno != ESRCH) return errno;
        got = idiom_wait_retry(p->pid, status, 0);
    }
    if (got == p->pid) { p->pid = 0; return 0; }
    if (got < 0) { int error = errno; if (error == ECHILD) p->pid = 0; return error; }
    return EINVAL;
}
static void idiom_process_dispose(void *opaque) {
    struct idiom_process_resource *p = opaque;
    int status = 0;
    if (p->pid > 0 && idiom_process_reap(p, true, &status)) abort();
    free(p);
}
static struct idiom_process_resource *idiom_process_lookup(uint64_t ticket) {
    for (struct idiom_resource *r = idiom_context_current()->resources; r; r = r->next) {
        if (r->dispose == idiom_process_dispose) {
            struct idiom_process_resource *p = r->value;
            if (p->ticket == ticket && p->pid > 0) return p;
        }
    }
    idiom_issue_raise("ProcessFailure", "invalid or completed process ticket"); return NULL;
}
static uint64_t idiom_process_start_scoped(idiom_list_str args) {
    if (!args.len || args.len > 4096 || !args.data[0][0]) {
        idiom_issue_raise("ProcessFailure", "invalid process argument list"); return 0;
    }
    struct idiom_runtime_context *ctx = idiom_context_current();
    struct idiom_resource *r = calloc(1, sizeof(*r));
    struct idiom_process_resource *p = calloc(1, sizeof(*p));
    char **argv = calloc(args.len + 1, sizeof(*argv));
    if (!r || !p || !argv) { free(r); free(p); free(argv); idiom_panic("out of memory"); }
    for (size_t i = 0; i < args.len; ++i) argv[i] = (char *)args.data[i];
    p->ticket = idiom_ticket_new();
    int code = posix_spawn(&p->pid, argv[0], NULL, NULL, argv, environ);
    free(argv);
    if (code) { free(r); free(p); idiom_issue_raise("ProcessFailure", "cannot start process"); return 0; }
    r->dispose = idiom_process_dispose; r->value = p;
    r->next = ctx->resources; ctx->resources = r;
    return p->ticket;
}
static int64_t idiom_process_finish(uint64_t ticket, bool cancel) {
    struct idiom_process_resource *p = idiom_process_lookup(ticket);
    int status = 0;
    if (idiom_process_reap(p, cancel, &status)) { idiom_issue_raise("ProcessFailure", "cannot wait for process"); return 0; }
    if (WIFEXITED(status)) return WEXITSTATUS(status);
    if (WIFSIGNALED(status)) return 128 + WTERMSIG(status);
    idiom_issue_raise("ProcessFailure", "unexpected process status"); return 0;
}
static int64_t idiom_process_wait_scoped(uint64_t ticket) { return idiom_process_finish(ticket, false); }
static int64_t idiom_process_cancel_scoped(uint64_t ticket) { return idiom_process_finish(ticket, true); }
static int64_t idiom_process_checked(idiom_list_str args) {
    uint64_t t = idiom_process_start_scoped(args);
    int64_t result = idiom_process_wait_scoped(t);
    /* Synchronous entry is the top node and cannot be a saved boundary. */
    struct idiom_runtime_context *ctx = idiom_context_current();
    struct idiom_resource *r = ctx->resources;
    idiom_resources_restore(ctx, r->next);
    return result;
}
static const char *idiom_environment_checked(const char *name) {
    const char *value = *name && !strchr(name, '=') ? getenv(name) : NULL;
    if (!value) { idiom_issue_raise("EnvironmentFailure", "environment variable unavailable"); return ""; }
    size_t n = strlen(value);
    if (!idiom_valid_utf8((const unsigned char *)value, n)) {
        idiom_issue_raise("EnvironmentFailure", "invalid UTF-8 environment value"); return "";
    }
    char *copy = idiom_alloc(n + 1); memcpy(copy, value, n + 1); return copy;
}
static const char *idiom_clock_checked(const char *kind) {
    if (strcmp(kind, "utc")) { idiom_issue_raise("ClockFailure", "unsupported clock selector"); return ""; }
    struct timespec ts; struct tm utc; char stamp[32];
    if (clock_gettime(CLOCK_REALTIME, &ts) || !gmtime_r(&ts.tv_sec, &utc) ||
        !strftime(stamp, sizeof stamp, "%Y-%m-%dT%H:%M:%SZ", &utc)) {
        idiom_issue_raise("ClockFailure", "cannot read UTC clock"); return "";
    }
    size_t n = strlen(stamp); char *copy = idiom_alloc(n + 1); memcpy(copy, stamp, n + 1); return copy;
}
static idiom_text_buffer idiom_buffer_empty(void) {
    idiom_text_buffer b = {NULL, 0, 0}; return b;
}
static void idiom_buffer_reserve(idiom_text_buffer *b, size_t target) {
    if (target <= b->cap) return;
    if (target > IDIOM_MAX_FILE_BYTES + 1) idiom_panic("text buffer too large");
    size_t cap = b->cap ? b->cap : 64;
    while (cap < target) {
        if (cap > (IDIOM_MAX_FILE_BYTES + 1)/2) { cap = IDIOM_MAX_FILE_BYTES + 1; break; }
        cap *= 2;
    }
    if (cap < target) idiom_panic("text buffer too large");
    b->data = b->data ? idiom_resize(b->data, cap) : idiom_alloc(cap);
    b->cap = cap;
}
static void idiom_buffer_append_n(idiom_text_buffer *b, const char *s, size_t n) {
    if (n > IDIOM_MAX_FILE_BYTES - b->len) idiom_panic("text buffer too large");
    idiom_buffer_reserve(b, b->len + n + 1);
    /* memmove is defined even if appending from a prior buffer snapshot. */
    memmove(b->data + b->len, s, n);
    b->len += n;
    b->data[b->len] = '\0';
}
static void idiom_buffer_append(idiom_text_buffer *b, const char *s) {
    idiom_buffer_append_n(b, s, strlen(s));
}
static const char *idiom_buffer_contents(idiom_text_buffer *b) {
    char *copy = idiom_alloc(b->len + 1);
    if (b->len) memcpy(copy, b->data, b->len);
    copy[b->len] = '\0';
    return copy;
}
/* Explicit bounded scratch memory: reset the uniquely owned buffer and free
   its backing allocation immediately, not at process exit. Snapshot strings
   returned by contents-of are independent and remain valid. */
static void idiom_gc_trace_buffer(const void *slot) {
    const idiom_text_buffer *b = slot;
    idiom_gc_mark_ptr(b->data);
}
static void idiom_buffer_clear(idiom_text_buffer *b) {
    idiom_free_owned(b->data);
    b->data = NULL;
    b->len = 0;
    b->cap = 0;
}
static const char *idiom_text_from_byte(int64_t n) {
    if (n < 1 || n > 127) idiom_panic("text byte must be ASCII 1..127");
    char *s = idiom_alloc(2);
    s[0] = (char)n; s[1] = '\0';
    return s;
}
static void idiom_io_failure(bool checked, const char *name, const char *reason) {
    if (checked) idiom_issue_raise(name, reason);
    idiom_panic(reason);
}
static const char *idiom_read_file_mode(const char *path, bool checked) {
    FILE *f = fopen(path, "rb");
    if (!f) idiom_io_failure(checked, "FileReadFailure", "cannot read file");
    idiom_text_buffer b = idiom_buffer_empty();
    char chunk[4096];
    bool failed = false;
    while (true) {
        size_t n = fread(chunk, 1, sizeof(chunk), f);
        if (n) idiom_buffer_append_n(&b, chunk, n);
        if (n < sizeof(chunk)) {
            failed = ferror(f) != 0;
            break;
        }
    }
    if (fclose(f)) failed = true;
    if (failed) idiom_io_failure(checked, "FileReadFailure", "cannot read file");
    if (!idiom_valid_utf8((const unsigned char *)(b.data ? b.data : ""), b.len))
        idiom_io_failure(checked, "FileReadFailure", "invalid UTF-8 or NUL in file");
    return b.data ? b.data : "";
}
static const char *idiom_read_file(const char *path) { return idiom_read_file_mode(path, false); }
static const char *idiom_read_file_checked(const char *path) { return idiom_read_file_mode(path, true); }
static void idiom_write_file_mode(const char *path, const char *content, bool checked) {
    FILE *f = fopen(path, "wb");
    if (!f) idiom_io_failure(checked, "FileWriteFailure", "cannot write file");
    size_t len = strlen(content);
    bool failed = len && fwrite(content, 1, len, f) != len;
    if (fclose(f)) failed = true;
    if (failed) idiom_io_failure(checked, "FileWriteFailure", "cannot write file");
}
static void idiom_write_file(const char *path, const char *content) { idiom_write_file_mode(path, content, false); }
static void idiom_write_file_checked(const char *path, const char *content) { idiom_write_file_mode(path, content, true); }
static bool idiom_file_exists(const char *path) {
    FILE *f = fopen(path, "rb");
    if (!f) return false;
    if (fclose(f)) idiom_panic("cannot read file");
    return true;
}


/* E1: independently owned, typed boolean lists. */
typedef struct { bool *data; size_t len; size_t cap; } idiom_list_bool;
static idiom_list_bool idiom_list_bool_empty(void) { idiom_list_bool s = {0}; return s; }
static void idiom_list_bool_append(idiom_list_bool *s, bool item) {
    if (s->len == s->cap) {
        size_t cap = s->cap ? s->cap * 2 : 4;
        if (cap < s->cap || cap > SIZE_MAX / sizeof(bool)) idiom_panic("list size overflow");
        s->data = s->data ? idiom_resize(s->data, cap * sizeof(bool)) : idiom_alloc(cap * sizeof(bool));
        s->cap = cap;
    }
    s->data[s->len++] = item;
}
static idiom_list_bool idiom_list_bool_single(bool x) {
    idiom_list_bool s = idiom_list_bool_empty(); idiom_list_bool_append(&s, x); return s;
}
static idiom_list_bool idiom_list_bool_copy(idiom_list_bool src) {
    idiom_list_bool s = idiom_list_bool_empty();
    if (src.len) {
        if (src.len > SIZE_MAX / sizeof(bool)) idiom_panic("list size overflow");
        s.data = idiom_alloc(src.len * sizeof(bool));
        memcpy(s.data, src.data, src.len * sizeof(bool)); s.len = s.cap = src.len;
    }
    return s;
}
static bool idiom_list_bool_get(idiom_list_bool s, int64_t index) { return s.data[idiom_check_index(index, s.len)]; }
static void idiom_list_bool_set(idiom_list_bool *s, int64_t index, bool value) { s->data[idiom_check_index(index, s->len)] = value; }
static void idiom_gc_trace_list_bool(const void *slot) { const idiom_list_bool *l=slot; idiom_gc_mark_ptr(l->data); }

/* E1B: interpolation values and depth-two lists of scalar leaves. */
static const char *idiom_interp_concat(const char *a,const char *b) {
    size_t na=strlen(a),nb=strlen(b);
    if(na==SIZE_MAX || nb>SIZE_MAX-na-1)idiom_panic("text size overflow");
    char *out=idiom_alloc(na+nb+1);memcpy(out,a,na);memcpy(out+na,b,nb+1);return out;
}
#define IDIOM_NESTED_LIST(TAG, INNER, COPY, TRACE) \
 typedef struct { INNER *data; size_t len; size_t cap; } idiom_list_list_##TAG; \
 static idiom_list_list_##TAG idiom_list_list_##TAG##_empty(void) { idiom_list_list_##TAG s={0};return s; } \
 static void idiom_list_list_##TAG##_append(idiom_list_list_##TAG *s,INNER value) { \
   if(s->len==s->cap){size_t cap=s->cap?s->cap*2:4; \
      if(cap<s->cap || cap>SIZE_MAX/sizeof(INNER))idiom_panic("list size overflow"); \
      s->data=s->data?idiom_resize(s->data,cap*sizeof(INNER)):idiom_alloc(cap*sizeof(INNER));s->cap=cap;} \
   s->data[s->len++]=COPY(value); } \
 static idiom_list_list_##TAG idiom_list_list_##TAG##_single(INNER value){idiom_list_list_##TAG s=idiom_list_list_##TAG##_empty();idiom_list_list_##TAG##_append(&s,value);return s;} \
 static idiom_list_list_##TAG idiom_list_list_##TAG##_copy(idiom_list_list_##TAG src){idiom_list_list_##TAG s=idiom_list_list_##TAG##_empty();for(size_t i=0;i<src.len;++i)idiom_list_list_##TAG##_append(&s,src.data[i]);return s;} \
 static INNER idiom_list_list_##TAG##_get(idiom_list_list_##TAG s,int64_t i){return s.data[idiom_check_index(i,s.len)];} \
 static void idiom_list_list_##TAG##_set(idiom_list_list_##TAG *s,int64_t i,INNER value){size_t pos=idiom_check_index(i,s->len);s->data[pos]=COPY(value);} \
 static void idiom_gc_trace_list_list_##TAG(const void *slot){const idiom_list_list_##TAG *s=slot;idiom_gc_mark_ptr(s->data);for(size_t i=0;i<s->len;++i)TRACE(&s->data[i]);}
IDIOM_NESTED_LIST(int, idiom_list_int, idiom_list_int_copy, idiom_gc_trace_list_int)
IDIOM_NESTED_LIST(bool, idiom_list_bool, idiom_list_bool_copy, idiom_gc_trace_list_bool)
IDIOM_NESTED_LIST(str, idiom_list_str, idiom_list_str_copy, idiom_gc_trace_list_str)
/* Kept available for source-generated deeper typed collections. */
/* E5D source-language task bridge. Only integer values cross threads.
 * Tasks are dynamically scoped to the nearest active exception frame.
 * No pthread cancellation or cross-thread managed pointers. */
typedef int64_t (*idiom_lang_task_fn)(int64_t);
struct idiom_lang_task_control { pthread_mutex_t lock; bool cancelled; };
struct idiom_lang_task_state {
    int64_t ticket, input, result;
    idiom_lang_task_fn callback;
    pthread_t thread;
    struct idiom_lang_task_control control;
    bool joined;
    bool failed;
    char diagnostic[4608];
};
static bool idiom_lang_task_requested(struct idiom_lang_task_control *control) {
    if (!control) return false;
    if (pthread_mutex_lock(&control->lock)) abort();
    bool value = control->cancelled;
    if (pthread_mutex_unlock(&control->lock)) abort();
    return value;
}
static void idiom_lang_task_request(struct idiom_lang_task_control *control) {
    if (pthread_mutex_lock(&control->lock)) abort();
    control->cancelled = true;
    if (pthread_mutex_unlock(&control->lock)) abort();
}
static bool idiom_lang_task_cancelled(void) {
    return idiom_lang_task_requested(idiom_context_current()->task_control);
}
static void *idiom_lang_task_worker(void *opaque) {
    struct idiom_lang_task_state *task = opaque;
    if (pthread_setcancelstate(PTHREAD_CANCEL_DISABLE, NULL)) abort();
    idiom_context_current()->task_control = &task->control;
    idiom_issue_push();
    if (setjmp(*idiom_issue_env()) == 0) {
        task->result = task->callback(task->input);
        if (idiom_lang_task_cancelled()) {
            task->failed = true;
            strcpy(task->diagnostic, "task cancelled");
        }
    } else {
        task->failed = true;
        const char *name = idiom_issue_name ? idiom_issue_name : "unknown";
        const char *message = idiom_issue_message ? idiom_issue_message : "<aggregate payload>";
        /* No worker-owned pointer is retained. Oversize UTF-8 is not truncated. */
        if (strlen(name) > 255 || strlen(message) > 4095) {
            strcpy(task->diagnostic, "worker issue exceeds transport limit");
        } else {
            int n = snprintf(task->diagnostic, sizeof task->diagnostic, "%s: %s", name, message);
            if (n < 0 || (size_t)n >= sizeof task->diagnostic) abort();
        }
    }
    idiom_issue_pop();
    idiom_cleanup();
    return NULL;
}
static void idiom_lang_task_dispose(void *opaque) {
    struct idiom_lang_task_state *task = opaque;
    if (!task->joined) {
        idiom_lang_task_request(&task->control);
        if (pthread_join(task->thread, NULL)) abort();
    }
    if (pthread_mutex_destroy(&task->control.lock)) abort();
    free(task);
}
static struct idiom_lang_task_state *idiom_lang_task_lookup(int64_t ticket) {
    for (struct idiom_resource *r = idiom_context_current()->resources; r; r = r->next) {
        if (r->dispose == idiom_lang_task_dispose) {
            struct idiom_lang_task_state *task = r->value;
            if (task->ticket == ticket && !task->joined) return task;
        }
    }
    idiom_issue_raise("TaskFailure", "invalid, foreign or joined task ticket");
    return NULL;
}
static int64_t idiom_lang_task_start(idiom_lang_task_fn callback, int64_t input) {
    struct idiom_runtime_context *ctx = idiom_context_current();
    if (!ctx->issue_top) {
        idiom_issue_raise("TaskFailure", "task start requires an active attempt scope");
        return 0;
    }
    size_t count = 0;
    for (struct idiom_resource *r = ctx->resources; r; r = r->next)
        if (r->dispose == idiom_lang_task_dispose) ++count;
    if (count >= 256) {
        idiom_issue_raise("TaskFailure", "task ticket limit exceeded");
        return 0;
    }
    struct idiom_lang_task_state *task = calloc(1, sizeof *task);
    struct idiom_resource *resource = calloc(1, sizeof *resource);
    if (!task || !resource) { free(task); free(resource); idiom_panic("out of memory"); }
    uint64_t ticket = idiom_ticket_new();
    if (ticket > INT64_MAX) abort();
    task->ticket = (int64_t)ticket; task->callback = callback; task->input = input;
    if (pthread_mutex_init(&task->control.lock, NULL)) {
        free(task); free(resource); idiom_issue_raise("TaskFailure", "cannot initialize task"); return 0;
    }
    if (pthread_create(&task->thread, NULL, idiom_lang_task_worker, task)) {
        if (pthread_mutex_destroy(&task->control.lock)) abort();
        free(task); free(resource); idiom_issue_raise("TaskFailure", "cannot start task"); return 0;
    }
    resource->dispose = idiom_lang_task_dispose; resource->value = task;
    resource->next = ctx->resources; ctx->resources = resource;
    return task->ticket;
}
static int64_t idiom_lang_task_cancel(int64_t ticket) {
    idiom_lang_task_request(&idiom_lang_task_lookup(ticket)->control);
    return 0;
}
static int64_t idiom_lang_task_join(int64_t ticket) {
    struct idiom_lang_task_state *task = idiom_lang_task_lookup(ticket);
    if (pthread_join(task->thread, NULL)) { idiom_issue_raise("TaskFailure", "cannot join task"); return 0; }
    task->joined = true;
    if (task->failed) { idiom_issue_raise("TaskFailure", task->diagnostic); return 0; }
    return task->result;
}
#endif
