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
#include <fcntl.h>
#include <unistd.h>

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
    bool in_resource_callback;
    struct idiom_lang_task_control *task_control;
};
static pthread_key_t idiom_context_key;
static pthread_once_t idiom_context_once = PTHREAD_ONCE_INIT;
void idiom_context_dispose(void *opaque);
void idiom_context_key_init(void){
    if (pthread_key_create(&idiom_context_key, idiom_context_dispose)) abort();
}
struct idiom_runtime_context *idiom_context_current(void){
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

void idiom_gc_charge(size_t bytes){
    if (SIZE_MAX - idiom_gc_pending_bytes < bytes) idiom_gc_pending_bytes = SIZE_MAX;
    else idiom_gc_pending_bytes += bytes;
    if (idiom_gc_pending_objects < SIZE_MAX) ++idiom_gc_pending_objects;
}

void idiom_panic(const char *reason){
    fprintf(stderr, "IDIOM-RUNTIME-ERROR: %s\n", reason);
    exit(70);
}
void *idiom_alloc(size_t bytes){
    void *p = malloc(bytes ? bytes : 1);
    if (!p) idiom_panic("out of memory");
    idiom_heap_node *node = malloc(sizeof(*node));
    if (!node) { free(p); idiom_panic("out of memory"); }
    node->ptr = p; node->live = 0; node->bytes = bytes ? bytes : 1; node->next = idiom_heap; idiom_heap = node;
    idiom_gc_charge(node->bytes);
    return p;
}
void *idiom_resize(void *ptr, size_t bytes){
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
void idiom_free_owned(void *ptr){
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

idiom_gc_root_node *idiom_gc_root_mark(void){ return idiom_gc_roots; }
idiom_gc_root_node *idiom_gc_temp_mark(void){ return idiom_gc_temps; }
void idiom_gc_root(void *slot, idiom_trace_callback trace){
    idiom_gc_root_node *n = malloc(sizeof(*n));
    if (!n) idiom_panic("out of memory");
    n->slot = slot; n->trace = trace; n->snapshot = NULL;
    n->next = idiom_gc_roots; idiom_gc_roots = n;
}
void idiom_gc_hold(const void *slot, size_t size, idiom_trace_callback trace){
    idiom_gc_root_node *n = malloc(sizeof(*n));
    if (!n) idiom_panic("out of memory");
    n->snapshot = malloc(size ? size : 1);
    if (!n->snapshot) { free(n); idiom_panic("out of memory"); }
    memcpy(n->snapshot, slot, size);
    n->slot = n->snapshot; n->trace = trace;
    n->next = idiom_gc_temps; idiom_gc_temps = n;
}
void idiom_gc_root_restore(idiom_gc_root_node *mark){
    while (idiom_gc_roots != mark) {
        if (!idiom_gc_roots) idiom_panic("invalid GC root scope");
        idiom_gc_root_node *n = idiom_gc_roots;
        idiom_gc_roots = n->next;
        free(n);
    }
}
void idiom_gc_temp_restore(idiom_gc_root_node *mark){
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
size_t idiom_gc_slot(const void *ptr){
    uintptr_t h = (uintptr_t)ptr >> 4;
    h ^= h >> 16;
    return (size_t)h & idiom_gc_mask;
}
bool idiom_gc_mark_ptr(const void *ptr){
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
void idiom_gc_trace_storage_cell(const void *slot){ (void)idiom_gc_mark_ptr(slot); }
void idiom_gc_trace_string(const void *slot){
    idiom_gc_mark_ptr(*(const char *const *)slot);
}
void idiom_gc_trace_buffer(const void *slot);
void idiom_gc_trace_list_int(const void *slot);
void idiom_gc_trace_list_str(const void *slot);
void idiom_gc_trace_resources(void);
/* A pending aggregate issue survives restoration of every stack root. */
void idiom_gc_collect(void){
    if (idiom_context_current()->in_resource_callback) idiom_panic("collection in resource callback");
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
    idiom_gc_trace_resources();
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
void idiom_gc_maybe_collect(void){
    if (idiom_context_current()->in_resource_callback) return; /* do not collect through unwinding frames */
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
    uint64_t planned_site; /* zero for legacy/non-file entries */
    idiom_trace_callback trace; /* optional typed registry-owned root */
};
void idiom_gc_trace_resources(void){
    for (struct idiom_resource *r = idiom_context_current()->resources; r; r = r->next)
        if (r->trace) r->trace(r->value);
}
void idiom_resources_restore(struct idiom_runtime_context *ctx, struct idiom_resource *mark){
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
typedef int64_t (*idiom_custom_acquirer)(int64_t);
typedef void (*idiom_custom_disposer)(int64_t);
typedef void *(*idiom_custom_box_acquirer)(int64_t);
typedef void (*idiom_custom_box_disposer)(void *);
struct idiom_issue_frame {
    jmp_buf env;
    idiom_gc_root_node *roots, *temps;
    struct idiom_issue_frame *previous;
    struct idiom_resource *resources;
    bool resource_plan_active;
    size_t resource_plan_count;
    uint64_t resource_plan[64]; /* innermost frame, reverse acquisition order */
    idiom_custom_acquirer resource_custom_acquirers[64];
    idiom_custom_disposer resource_custom_disposers[64];
    idiom_custom_box_acquirer resource_box_acquirers[64];
    idiom_custom_box_disposer resource_box_disposers[64];
    idiom_trace_callback resource_box_tracers[64];
    uint64_t resource_transfer_sources[64]; /* compiler-registered source sites */
    bool resource_same_frame_moves[64];
    /* Owner-cell bindings and operation sites are distinct from cleanup slots. */
    uint64_t resource_owner_bindings[64];
    uint64_t resource_replacement_sites[64];
    size_t resource_replacement_slots[64], resource_replacement_count;
    unsigned char *resource_exit_rows, *resource_exit_modes;
    int64_t *resource_exit_origins;
    size_t resource_exit_count;
    bool resource_exit_active, resource_exit_checked;
    bool resource_exact_exception;
    const char **resource_exit_issues;
    uint64_t *resource_exit_owner_sites;
    bool resource_exact_owner_sites;
    int64_t resource_exception_origin;

};
/* Destructors receive the actual context; POSIX has already cleared TLS. */
void idiom_context_dispose(void *opaque){
    struct idiom_runtime_context *ctx = opaque;
    if (!ctx) return;
    idiom_resources_restore(ctx, NULL);
    while (ctx->issue_top) { struct idiom_issue_frame *f = ctx->issue_top; ctx->issue_top = f->previous; free(f->resource_exit_rows); free(f->resource_exit_modes); free(f->resource_exit_origins); free(f->resource_exit_issues); free(f->resource_exit_owner_sites); free(f); }
    while (ctx->roots) { idiom_gc_root_node *r = ctx->roots; ctx->roots = r->next; free(r); }
    while (ctx->temps) { idiom_gc_root_node *r = ctx->temps; ctx->temps = r->next; free(r->snapshot); free(r); }
    while (ctx->heap) { idiom_heap_node *n = ctx->heap; ctx->heap = n->next; free(n->ptr); free(n); }
    free(ctx->index); free(ctx->issue_message); free(ctx);
}
void idiom_cleanup(void){
    struct idiom_runtime_context *ctx = idiom_context_current();
    if (pthread_setspecific(idiom_context_key, NULL)) abort();
    idiom_context_dispose(ctx);
}
void idiom_issue_push(void){
    if (idiom_context_current()->in_resource_callback) idiom_panic("resource callback attempted nested issue scope");
    struct idiom_issue_frame *f = malloc(sizeof(*f));
    if (!f) idiom_panic("out of memory");
    f->roots = idiom_gc_root_mark(); f->temps = idiom_gc_temp_mark();
    f->resources = idiom_context_current()->resources;
    f->resource_plan_active = false; f->resource_plan_count = 0;
    memset(f->resource_custom_acquirers, 0, sizeof f->resource_custom_acquirers);
    memset(f->resource_custom_disposers, 0, sizeof f->resource_custom_disposers);
    memset(f->resource_box_acquirers, 0, sizeof f->resource_box_acquirers);
    memset(f->resource_box_disposers, 0, sizeof f->resource_box_disposers);
    memset(f->resource_box_tracers, 0, sizeof f->resource_box_tracers);
    memset(f->resource_transfer_sources, 0, sizeof f->resource_transfer_sources);
    memset(f->resource_same_frame_moves, 0, sizeof f->resource_same_frame_moves);
    memset(f->resource_owner_bindings, 0, sizeof f->resource_owner_bindings);
    f->resource_replacement_count = 0;
    f->resource_exit_rows = NULL; f->resource_exit_modes = NULL; f->resource_exit_origins = NULL; f->resource_exit_count = 0;
    f->resource_exit_active = false; f->resource_exit_checked = false;
    f->resource_exact_exception = false; f->resource_exception_origin = -1; f->resource_exit_issues = NULL;
    f->resource_exit_owner_sites = NULL; f->resource_exact_owner_sites = false;
    f->previous = idiom_issue_top; idiom_issue_top = f;
}
jmp_buf *idiom_issue_env(void){
    if (!idiom_issue_top) idiom_panic("missing issue handler");
    return &idiom_issue_top->env;
}
void idiom_file_resource_dispose(void *opaque);
void idiom_buffer_resource_dispose(void *opaque);
bool idiom_file_resource_live(void *opaque);
bool idiom_buffer_resource_live(void *opaque);
void idiom_custom_resource_dispose(void *opaque);
bool idiom_custom_resource_live(void *opaque);
bool idiom_custom_disposer_matches(void *opaque, idiom_custom_disposer dispose);
bool idiom_custom_box_matches(void *opaque, idiom_custom_box_disposer dispose, idiom_trace_callback trace);
void idiom_custom_trace(const void *opaque);
bool idiom_custom_owner_matches(void *opaque, const struct idiom_issue_frame *f, size_t i);
uint64_t idiom_custom_owner_site(void *opaque);
/* High two bits identify the physical disposal class. 00=file, 10=buffer,
 * 01=user scalar contract, 11=invalid. Existing canonical file/buffer
 * plans (with sites below 2^62) keep their representation. */
uint64_t idiom_resource_site_mask(void){ return UINT64_MAX >> 2; }
uint64_t idiom_custom_plan_key(uint64_t site){
    if (!site || site > idiom_resource_site_mask()) idiom_panic("invalid acquisition site");
    return site | (UINT64_C(1) << 62);
}
uint64_t idiom_buffer_plan_key(uint64_t site){
    if (!site || site > idiom_resource_site_mask()) idiom_panic("invalid acquisition site");
    return site | (UINT64_C(1) << 63);
}
/* A checked frame carries its compiler-generated typed slot contract.  Copy
 * the array onto the heap frame so no automatic value is read after longjmp. */
void idiom_issue_resource_plan(const uint64_t *sites, size_t count){
    struct idiom_issue_frame *f = idiom_issue_top;
    if (!f || f->resource_plan_active || count > 64 || (count && !sites) ||
        f->resources != idiom_context_current()->resources)
        idiom_panic("invalid resource cleanup plan");
    for (size_t i = 0; i < count; ++i) {
        if (!(sites[i] & idiom_resource_site_mask()) || (sites[i] >> 62) == 3) idiom_panic("invalid acquisition site");
        for (size_t j = 0; j < i; ++j)
            if ((sites[i] & idiom_resource_site_mask()) == (sites[j] & idiom_resource_site_mask()))
                idiom_panic("duplicate acquisition site");
        f->resource_plan[i] = sites[i];
    }
    f->resource_plan_count = count; f->resource_plan_active = true;
}
void idiom_issue_custom_plan(uint64_t site, idiom_custom_acquirer acquire, idiom_custom_disposer dispose){
    struct idiom_issue_frame *f = idiom_issue_top;
    if (!f || !f->resource_plan_active || f->resource_exit_active || !acquire || !dispose ||
        f->resources != idiom_context_current()->resources)
        idiom_panic("invalid custom resource contract");
    uint64_t key = idiom_custom_plan_key(site);
    for (size_t i = 0; i < f->resource_plan_count; ++i) {
        if (f->resource_plan[i] == key && !f->resource_custom_acquirers[i] && !f->resource_custom_disposers[i] && !f->resource_box_acquirers[i] && !f->resource_box_disposers[i] && !f->resource_box_tracers[i]) {
            f->resource_custom_acquirers[i] = acquire;
            f->resource_custom_disposers[i] = dispose;
            return;
        }
    }
    idiom_panic("invalid custom resource contract site");
}
/* A custom slot has exactly one complete scalar or managed-box contract. */
void idiom_issue_custom_box_plan(uint64_t site, idiom_custom_box_acquirer acquire, idiom_custom_box_disposer dispose, idiom_trace_callback trace){
    struct idiom_issue_frame *f = idiom_issue_top;
    if (!f || !f->resource_plan_active || f->resource_exit_active || !acquire || !dispose || !trace || f->resources != idiom_context_current()->resources)
        idiom_panic("invalid boxed resource contract");
    uint64_t key = idiom_custom_plan_key(site);
    for (size_t i = 0; i < f->resource_plan_count; ++i) {
        if (f->resource_plan[i] == key && !f->resource_custom_acquirers[i] && !f->resource_custom_disposers[i] && !f->resource_box_acquirers[i] && !f->resource_box_disposers[i] && !f->resource_box_tracers[i]) {
            f->resource_box_acquirers[i] = acquire; f->resource_box_disposers[i] = dispose; f->resource_box_tracers[i] = trace;
            return;
        }
    }
    idiom_panic("invalid boxed resource contract site");
}
bool idiom_custom_slot_valid(struct idiom_issue_frame *f, size_t i){
    bool scalar = f->resource_custom_acquirers[i] && f->resource_custom_disposers[i] && !f->resource_box_acquirers[i] && !f->resource_box_disposers[i] && !f->resource_box_tracers[i];
    bool box = !f->resource_custom_acquirers[i] && !f->resource_custom_disposers[i] && f->resource_box_acquirers[i] && f->resource_box_disposers[i] && f->resource_box_tracers[i];
    return scalar || box;
}
/* Register a transfer-only destination after installing its callback profile.
 * The parent's actual resource vector is still checked at commitment. */
void idiom_issue_custom_transfer_plan(uint64_t destination, uint64_t source){
    struct idiom_issue_frame *f = idiom_issue_top;
    struct idiom_issue_frame *parent = f ? f->previous : NULL;
    if (!f || !parent || !f->resource_plan_active || !parent->resource_plan_active || f->resource_exit_active || !parent->resource_exit_active || parent->resource_exit_checked ||
        f->resources != idiom_context_current()->resources) idiom_panic("invalid custom transfer plan");
    uint64_t dk = idiom_custom_plan_key(destination), sk = idiom_custom_plan_key(source);
    for (size_t i = 0; i < f->resource_plan_count; ++i) {
        if (f->resource_plan[i] != dk || f->resource_transfer_sources[i] || !idiom_custom_slot_valid(f,i)) continue;
        for (size_t j = 0; j < parent->resource_plan_count; ++j) {
            if (parent->resource_plan[j] == sk && idiom_custom_slot_valid(parent,j)) {
                f->resource_transfer_sources[i] = sk;
                return;
            }
        }
    }
    idiom_panic("invalid custom transfer plan site");
}
/* A mutable source retains its tombstone and acquisition history. The
 * destination is a fresh immutable slot in the same lexical plan. All
 * callback profiles are checked when the exit plan is installed. */
void idiom_issue_custom_owner_move_plan(uint64_t destination, uint64_t source){
    struct idiom_issue_frame *f = idiom_issue_top;
    uint64_t dk = idiom_custom_plan_key(destination), sk = idiom_custom_plan_key(source);
    if (!f || !f->resource_plan_active || f->resource_exit_active || f->resources != idiom_context_current()->resources || dk == sk)
        idiom_panic("invalid same-frame owner move plan");
    for (size_t i=0; i<f->resource_plan_count; ++i) {
        if (f->resource_plan[i]!=dk || f->resource_transfer_sources[i] || !idiom_custom_slot_valid(f,i)) continue;
        for (size_t j=i+1; j<f->resource_plan_count; ++j) if (f->resource_plan[j]==sk) {
            f->resource_transfer_sources[i]=sk; f->resource_same_frame_moves[i]=true; return;
        }
    }
    idiom_panic("invalid same-frame owner move site");
}
bool idiom_custom_same_contract(const struct idiom_issue_frame *a, size_t i, const struct idiom_issue_frame *b, size_t j){
    return a->resource_custom_acquirers[i]==b->resource_custom_acquirers[j] &&
        a->resource_custom_disposers[i]==b->resource_custom_disposers[j] &&
        a->resource_box_acquirers[i]==b->resource_box_acquirers[j] &&
        a->resource_box_disposers[i]==b->resource_box_disposers[j] &&
        a->resource_box_tracers[i]==b->resource_box_tracers[j];
}
/* Reserve a custom destination in the parent frame before child entry. */
void idiom_issue_custom_promotion_plan(uint64_t destination, uint64_t source){
    struct idiom_issue_frame *f = idiom_issue_top;
    if (!f || !f->resource_plan_active || f->resource_exit_active || f->resources != idiom_context_current()->resources)
        idiom_panic("invalid custom promotion plan");
    uint64_t dk = idiom_custom_plan_key(destination), sk = idiom_custom_plan_key(source);
    if (dk == sk) idiom_panic("invalid custom promotion plan site");
    for (size_t i=0; i<f->resource_plan_count; ++i) {
        if (f->resource_plan[i] == dk && !f->resource_transfer_sources[i] && idiom_custom_slot_valid(f,i)) {
            f->resource_transfer_sources[i] = sk | (UINT64_C(1)<<63);
            return;
        }
    }
    idiom_panic("invalid custom promotion plan site");
}
/* Native CFG projection: one row per reachable scope-exit edge, in
 * reverse acquisition-slot order. Masks: absent=1, live=2, consumed=4.
 * Mode 0 is fallthrough, 1 is exceptional, 2 is explicit return/break/continue.
 * Explicit nonlocal exits supply their canonical origin; fallthrough and
 * exceptional exits select a compatible row in their respective mode. */
/* Opt-in owner-cell plan. A binding maps to one stable physical cleanup
 * slot and a finite set of distinct source acquisition operations. */
void idiom_issue_custom_owner_plan(uint64_t binding, uint64_t slot){
    struct idiom_issue_frame *f = idiom_issue_top;
    uint64_t key = idiom_custom_plan_key(slot);
    if (!f || !binding || !f->resource_plan_active || f->resource_exit_active ||
        f->resources != idiom_context_current()->resources) idiom_panic("invalid owner cell plan");
    size_t i = 0;
    for (; i < f->resource_plan_count && f->resource_plan[i] != key; ++i) {}
    if (i == f->resource_plan_count || !idiom_custom_slot_valid(f, i) ||
        f->resource_transfer_sources[i] || f->resource_owner_bindings[i]) idiom_panic("invalid owner cell slot");
    for (size_t j = 0; j < f->resource_plan_count; ++j)
        if (f->resource_owner_bindings[j] == binding) idiom_panic("duplicate owner binding");
    f->resource_owner_bindings[i] = binding;
}
void idiom_issue_custom_replacement_plan(uint64_t binding, uint64_t operation){
    struct idiom_issue_frame *f = idiom_issue_top;
    if (!f || !binding || !operation || operation > idiom_resource_site_mask() ||
        !f->resource_plan_active || f->resource_exit_active || f->resource_replacement_count == 64 ||
        f->resources != idiom_context_current()->resources) idiom_panic("invalid owner replacement plan");
    size_t slot = f->resource_plan_count;
    for (size_t i = 0; i < f->resource_plan_count; ++i) {
        if (f->resource_owner_bindings[i] == binding) slot = i;
        if ((f->resource_plan[i] & idiom_resource_site_mask()) == operation) idiom_panic("replacement aliases acquisition slot");
    }
    if (slot == f->resource_plan_count) idiom_panic("unknown owner binding");
    for (size_t i = 0; i < f->resource_replacement_count; ++i)
        if (f->resource_replacement_sites[i] == operation) idiom_panic("duplicate replacement operation");
    size_t n = f->resource_replacement_count++;
    f->resource_replacement_sites[n] = operation;
    f->resource_replacement_slots[n] = slot;
}
bool idiom_custom_replacement_allowed(const struct idiom_issue_frame *f, size_t slot, uint64_t operation){
    for (size_t i = 0; i < f->resource_replacement_count; ++i)
        if (f->resource_replacement_sites[i] == operation && f->resource_replacement_slots[i] == slot) return true;
    return false;
}
void idiom_issue_resource_exit_plan(const unsigned char *rows, const int64_t *origins, const unsigned char *modes, size_t count){
    struct idiom_issue_frame *f = idiom_issue_top;
    if (!f || !f->resource_plan_active) idiom_panic("missing resource cleanup plan");
    if (f->resource_exit_active ||
        !f->resource_plan_count || count > 16384 || (count && (!rows || !origins || !modes)) ||
        f->resources != idiom_context_current()->resources)
        idiom_panic("invalid resource exit schedule");
    for (size_t i = 0; i < f->resource_plan_count; ++i)
        if ((f->resource_plan[i] >> 62) == 1 && (!idiom_custom_slot_valid(f, i) ||
            (f->resource_owner_bindings[i] && f->resource_transfer_sources[i])))
            idiom_panic("missing custom resource contract");
    for (size_t i=0;i<f->resource_plan_count;i++) if(f->resource_same_frame_moves[i]) {
        size_t j=i+1;while(j<f->resource_plan_count && f->resource_plan[j]!=f->resource_transfer_sources[i])j++;
        if(j==f->resource_plan_count || !f->resource_owner_bindings[j] || !idiom_custom_slot_valid(f,j) || !idiom_custom_same_contract(f,i,f,j))
            idiom_panic("invalid same-frame owner move contract");
    }
    size_t bytes = count * f->resource_plan_count;
    for (size_t i = 0; i < bytes; ++i)
        if (rows[i] != 1 && rows[i] != 2 && rows[i] != 4) idiom_panic("invalid resource exit state");
    for (size_t i = 0; i < count; ++i)
        if (origins[i] < 0 || modes[i] > 2) idiom_panic("invalid resource exit origin");
    if (bytes) {
        f->resource_exit_rows = malloc(bytes);
        f->resource_exit_modes = malloc(count);
        f->resource_exit_origins = malloc(count * sizeof *origins);
        if (!f->resource_exit_rows || !f->resource_exit_modes || !f->resource_exit_origins) idiom_panic("out of memory");
        memcpy(f->resource_exit_rows, rows, bytes);
        memcpy(f->resource_exit_modes, modes, count);
        memcpy(f->resource_exit_origins, origins, count * sizeof *origins);
    }
    f->resource_exit_count = count;
    f->resource_exit_active = true;
}
/* Generated resource-bearing frames require this contract; the old C-only
 * runtime API remains available for previous plan-only artifacts. */
void idiom_issue_resource_exit_assert(void){
    if (!idiom_issue_top || !idiom_issue_top->resource_exit_active)
        idiom_panic("missing resource exit schedule");
}
/* Opt-in exact exceptional CFG origin selection. */
void idiom_issue_resource_exact_exception(const char *const *issues, size_t count){
    struct idiom_issue_frame *f = idiom_issue_top;
    if (!f || !f->resource_exit_active || f->resource_exit_checked || f->resource_exact_exception ||
        count != f->resource_exit_count || (count && !issues))
        idiom_panic("invalid exact exceptional schedule");
    if (count) {
        f->resource_exit_issues = malloc(count * sizeof *issues);
        if (!f->resource_exit_issues) idiom_panic("out of memory");
        for (size_t i = 0; i < count; ++i) {
            if (!issues[i] || ((issues[i][0] != 0) != (f->resource_exit_modes[i] == 1)))
                idiom_panic("invalid exact exceptional issue");
            f->resource_exit_issues[i] = issues[i]; /* compiler-generated string literals */
        }
    }
    f->resource_exact_exception = true;
}
/* Optional path-specific acquisition column, aligned with the exact liveness
 * and exceptional-origin rows. Zero denotes absent or non-owner slots. */
void idiom_issue_resource_exact_owner_sites(const uint64_t *sites, size_t count){
    struct idiom_issue_frame *f = idiom_issue_top;
    if (!f || !f->resource_exit_active || f->resource_exit_checked || f->resource_exact_owner_sites ||
        !f->resource_exact_exception || count != f->resource_exit_count || (count && !sites))
        idiom_panic("invalid exact owner acquisition schedule");
    size_t n = count * f->resource_plan_count;
    for (size_t i = 0; i < n; ++i) {
        size_t slot = i % f->resource_plan_count;
        uint64_t site = sites[i];
        if (!f->resource_owner_bindings[slot] || f->resource_exit_rows[i] == 1) {
            if (site) idiom_panic("unexpected owner acquisition site");
        } else if (!site || (site != (f->resource_plan[slot] & idiom_resource_site_mask()) &&
                            !idiom_custom_replacement_allowed(f, slot, site))) {
            idiom_panic("invalid owner acquisition site");
        }
    }
    if (n) {
        f->resource_exit_owner_sites = malloc(n * sizeof *sites);
        if (!f->resource_exit_owner_sites) idiom_panic("out of memory");
        memcpy(f->resource_exit_owner_sites, sites, n * sizeof *sites);
    }
    f->resource_exact_owner_sites = true;
}
/* Bound origin updates to the current routine's active heap frames. */
void idiom_issue_note_origin(void *mark, int64_t origin){
    if (origin < 0) idiom_panic("invalid exceptional operation origin");
    struct idiom_issue_frame *f = idiom_issue_top;
    while (f != mark) {
        if (!f) idiom_panic("invalid exceptional origin frame mark");
        f = f->previous;
    }
    f = idiom_issue_top;
    while (f != mark) {
        if (!f) idiom_panic("invalid exceptional origin frame mark");
        if (f->resource_exact_exception && !f->resource_exit_checked)
            f->resource_exception_origin = origin;
        f = f->previous;
    }
}
/* Validate the whole plan before disposing anything. Acquisitions execute
 * in declaration order; failures and early exits can leave a prefix only.
 * Closed and moved tokens retain the same acquisition slot. */
size_t idiom_issue_resource_plan_check_from(struct idiom_issue_frame *f, struct idiom_resource *head){
    size_t count = 0;
    struct idiom_resource *r = head;
    while (r != f->resources) {
        if (!r) idiom_panic("invalid resource frame boundary");
        if (r->planned_site || r->dispose == idiom_file_resource_dispose || r->dispose == idiom_buffer_resource_dispose || r->dispose == idiom_custom_resource_dispose) {
            if (!r->planned_site || count == 64) idiom_panic("unplanned file resource");
            unsigned cls = (unsigned)(r->planned_site >> 62);
            if (cls == 3 || (cls == 2 ? r->dispose != idiom_buffer_resource_dispose :
                cls == 1 ? r->dispose != idiom_custom_resource_dispose : r->dispose != idiom_file_resource_dispose))
                idiom_panic("resource cleanup type mismatch");
            ++count;
        }
        r = r->next;
    }
    if (count > f->resource_plan_count) idiom_panic("resource cleanup plan overflow");
    size_t i = f->resource_plan_count - count;
    for (r = head; r != f->resources; r = r->next) {
        if (!r->planned_site) continue;
        if (r->planned_site != f->resource_plan[i]) idiom_panic("resource cleanup order mismatch");
        if ((r->planned_site >> 62) == 1) {
            if (!idiom_custom_slot_valid(f, i) || !idiom_custom_owner_matches(r->value, f, i)) idiom_panic("custom resource contract mismatch");
            if (f->resource_box_acquirers[i]) {
                if (r->trace != idiom_custom_trace || !idiom_custom_box_matches(r->value, f->resource_box_disposers[i], f->resource_box_tracers[i])) idiom_panic("boxed resource contract mismatch");
            } else if (r->trace || !idiom_custom_disposer_matches(r->value, f->resource_custom_disposers[i])) idiom_panic("custom resource disposer mismatch");
        }
        ++i;
    }
    return count;
}
size_t idiom_issue_resource_plan_check(struct idiom_issue_frame *f){
    return idiom_issue_resource_plan_check_from(f, idiom_context_current()->resources);
}
/* Validate the actual acquisition state vector before invoking any disposer.
 * Explicit nonlocal edges must match the supplied canonical origin. Normal
 * and exceptional exits are mode-specific candidate-row selection. The
 * exceptional transfer's later pop is not a second source CFG exit. */
void idiom_issue_resource_exit_check(struct idiom_issue_frame *f, size_t count, unsigned mode, int64_t origin, unsigned char *actual){
    memset(actual, 1, f->resource_plan_count);
    if (!f->resource_exit_active) return;
    if (f->resource_exit_checked) {
        if (idiom_context_current()->resources != f->resources)
            idiom_panic("resource frame reused after exit");
        return;
    }
    if (mode > 2) idiom_panic("missing resource transfer edge");
    uint64_t actual_sites[64] = {0};
    size_t slot = f->resource_plan_count - count;
    for (struct idiom_resource *r = idiom_context_current()->resources; r != f->resources; r = r->next) {
        if (!r->planned_site) continue;
        unsigned cls = (unsigned)(r->planned_site >> 62);
        bool live = cls == 2 ? idiom_buffer_resource_live(r->value) : cls == 1 ? idiom_custom_resource_live(r->value) : idiom_file_resource_live(r->value);
        if (f->resource_owner_bindings[slot]) actual_sites[slot] = idiom_custom_owner_site(r->value);
        actual[slot++] = live ? 2 : 4;
    }
    for (size_t i = 0; i < f->resource_exit_count; ++i) {
        if (f->resource_exit_modes[i] != mode || ((mode == 2 || (mode == 1 && f->resource_exact_exception)) && f->resource_exit_origins[i] != origin)) continue;
        if (mode == 1 && f->resource_exact_exception &&
            (!idiom_issue_name || strcmp(f->resource_exit_issues[i], idiom_issue_name))) continue;
        bool match = true;
        for (size_t j = 0; j < f->resource_plan_count; ++j)
            if (f->resource_exit_rows[i * f->resource_plan_count + j] != actual[j] ||
                (f->resource_exact_owner_sites && f->resource_exit_owner_sites[i * f->resource_plan_count + j] != actual_sites[j])) { match = false; break; }
        if (match) { f->resource_exit_checked = true; return; }
    }
    idiom_panic("resource exit state not admitted by CFG schedule");
}
void idiom_issue_resources_restore(struct idiom_issue_frame *f, unsigned mode, int64_t origin){
    struct idiom_runtime_context *ctx = idiom_context_current();
    if (!f->resource_plan_active) {
        idiom_resources_restore(ctx, f->resources);
        return;
    }
    size_t count = idiom_issue_resource_plan_check(f);
    unsigned char actual[64];
    idiom_issue_resource_exit_check(f, count, mode, origin, actual);
    size_t slot = f->resource_plan_count - count;
    /* A planned slot selects the typed disposer; ordinary runtime resources
     * keep their existing callbacks and relative stack order. */
    while (ctx->resources != f->resources) {
        struct idiom_resource *r = ctx->resources;
        ctx->resources = r->next;
        if (r->planned_site) {
            if (slot >= f->resource_plan_count || r->planned_site != f->resource_plan[slot++])
                idiom_panic("resource cleanup order mismatch");
            /* The accepted row authorizes actual live disposal. A consumed
             * acquisition is a tombstone: destroy its registry payload only. */
            if (f->resource_exit_active && actual[slot - 1] == 4) free(r->value);
            else if ((r->planned_site >> 62) == 2) idiom_buffer_resource_dispose(r->value);
            else if ((r->planned_site >> 62) == 1) idiom_custom_resource_dispose(r->value);
            else idiom_file_resource_dispose(r->value);
        } else {
            r->dispose(r->value);
        }
        free(r);
    }
    if (slot != f->resource_plan_count) idiom_panic("incomplete resource cleanup plan");
}
void idiom_issue_pop_mode(unsigned mode, int64_t origin){
    if (!idiom_issue_top) idiom_panic("missing issue handler");
    struct idiom_issue_frame *f = idiom_issue_top;
    idiom_issue_resources_restore(f, mode, origin);
    idiom_issue_top = f->previous;
    free(f->resource_exit_rows); free(f->resource_exit_modes); free(f->resource_exit_origins); free(f->resource_exit_issues); free(f->resource_exit_owner_sites); free(f);
}
void idiom_issue_pop(void){ idiom_issue_pop_mode(0, -1); }
void *idiom_issue_mark(void){ return idiom_issue_top; }
void idiom_issue_restore(void *mark){
    while (idiom_issue_top != mark) {
        if (!idiom_issue_top) idiom_panic("invalid issue frame mark");
        idiom_issue_pop_mode(3, -1); /* legacy plan-only callers */
    }
}
void idiom_issue_restore_edge(void *mark, int64_t origin){
    if (origin < 0) idiom_panic("invalid resource transfer origin");
    while (idiom_issue_top != mark) {
        if (!idiom_issue_top) idiom_panic("invalid issue frame mark");
        idiom_issue_pop_mode(2, origin);
    }
}
void idiom_issue_transfer(void){
    if (!idiom_issue_top) {
        fprintf(stderr, "IDIOM-UNHANDLED-ISSUE: %s: %s\n", idiom_issue_name, idiom_issue_message ? idiom_issue_message : "<aggregate payload>");
        free(idiom_issue_message); idiom_issue_message = NULL; idiom_issue_name = NULL;
        idiom_cleanup(); exit(70);
    }
    idiom_issue_resources_restore(idiom_issue_top, 1, idiom_issue_top->resource_exception_origin);
    idiom_gc_root_restore(idiom_issue_top->roots);
    idiom_gc_temp_restore(idiom_issue_top->temps);
    longjmp(idiom_issue_top->env, 1);
}
void idiom_issue_raise(const char *name, const char *message){
    if (idiom_context_current()->in_resource_callback) idiom_panic("checked issue escaped resource callback");
    size_t n = strlen(message);
    char *copy = malloc(n + 1);
    if (!copy) idiom_panic("out of memory");
    memcpy(copy, message, n + 1);
    idiom_issue_box = NULL; idiom_issue_box_size = 0; idiom_issue_box_trace = NULL;
    free(idiom_issue_message); idiom_issue_message = copy; idiom_issue_name = name;
    idiom_issue_transfer();
}
const char *idiom_issue_take(const char *expected){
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
void idiom_issue_raise_box(const char *name, const void *value, size_t size, idiom_trace_callback trace){
    if (idiom_context_current()->in_resource_callback) idiom_panic("checked issue escaped resource callback");
    if (!size || !trace) idiom_panic("invalid aggregate issue payload");
    void *box = idiom_alloc(size);
    memcpy(box, value, size);
    free(idiom_issue_message); idiom_issue_message = NULL;
    idiom_issue_name = name; idiom_issue_box = box;
    idiom_issue_box_size = size; idiom_issue_box_trace = trace;
    idiom_issue_transfer();
}
void *idiom_issue_take_box(const char *expected, size_t size){
    if (!idiom_issue_name) idiom_panic("missing pending issue");
    idiom_issue_pop();
    if (strcmp(expected, idiom_issue_name)) idiom_issue_transfer();
    if (!idiom_issue_box || idiom_issue_box_size != size) idiom_panic("invalid aggregate issue payload");
    void *result = idiom_issue_box;
    idiom_issue_box = NULL; idiom_issue_box_size = 0; idiom_issue_box_trace = NULL; idiom_issue_name = NULL;
    return result;
}
/* E4C: scalar payloads have a canonical lossless textual transport. */
bool idiom_issue_matches(const char *name){
    return idiom_issue_name && strcmp(name, idiom_issue_name) == 0;
}
void idiom_issue_raise_int(const char *name, int64_t value){
    char b[32]; (void)snprintf(b, sizeof b, "%" PRId64, value);
    idiom_issue_raise(name, b);
}
void idiom_issue_raise_bool(const char *name, bool value){
    idiom_issue_raise(name, value ? "true" : "false");
}
int64_t idiom_issue_take_int(const char *name){
    const char *s = idiom_issue_take(name);
    char *end = NULL; intmax_t n = strtoimax(s, &end, 10);
    if (end == s || *end || n < INT64_MIN || n > INT64_MAX) idiom_panic("invalid integer issue payload");
    return (int64_t)n;
}
bool idiom_issue_take_bool(const char *name){
    const char *s = idiom_issue_take(name);
    if (!strcmp(s, "true")) return true;
    if (!strcmp(s, "false")) return false;
    idiom_panic("invalid boolean issue payload"); return false;
}

int64_t idiom_checked_size(size_t n){
    if (n > INT64_MAX) idiom_panic("length overflow");
    return (int64_t)n;
}
int64_t idiom_add(int64_t x, int64_t y){
    if ((y > 0 && x > INT64_MAX - y) || (y < 0 && x < INT64_MIN - y)) idiom_panic("integer overflow");
    return x + y;
}
int64_t idiom_sub(int64_t x, int64_t y){
    if ((y < 0 && x > INT64_MAX + y) || (y > 0 && x < INT64_MIN + y)) idiom_panic("integer overflow");
    return x - y;
}
int64_t idiom_neg(int64_t x){
    if (x == INT64_MIN) idiom_panic("integer overflow");
    return -x;
}
int64_t idiom_mul(int64_t x, int64_t y){
    if (x == 0 || y == 0) return 0;
    if ((x == -1 && y == INT64_MIN) || (y == -1 && x == INT64_MIN)) idiom_panic("integer overflow");
    if ((x > 0 && y > 0 && x > INT64_MAX / y) ||
        (x > 0 && y < 0 && y < INT64_MIN / x) ||
        (x < 0 && y > 0 && x < INT64_MIN / y) ||
        (x < 0 && y < 0 && x < INT64_MAX / y)) idiom_panic("integer overflow");
    return x * y;
}
int64_t idiom_stride(int64_t step){
    if (step <= 0) idiom_panic("range step must be positive");
    return step;
}
#include <math.h>
#define IDIOM_FP_INLINE static inline
IDIOM_FP_INLINE double idiom_fp_checked(double x) {
    if (!isfinite(x)) idiom_panic("real domain error or overflow");
    return x;
}
IDIOM_FP_INLINE double idiom_fp_literal(const char *s) {
    char *end = NULL;
    double x = strtod(s, &end);
    if (s == end || *end) idiom_panic("invalid real literal");
    return idiom_fp_checked(x);
}
IDIOM_FP_INLINE double idiom_fp_div(double x,double y) {
    if (y == 0.0) idiom_panic("real division by zero");
    return idiom_fp_checked(x/y);
}
IDIOM_FP_INLINE int64_t idiom_fp_asInteger(double x) {
    if (!isfinite(x) || x < -0x1p63 || x >= 0x1p63) idiom_panic("integer conversion out of range");
    return (int64_t)x;
}
IDIOM_FP_INLINE int64_t idiom_fp_identity(int64_t x) {return x;}
IDIOM_FP_INLINE double idiom_fp_asReal(double x) {return x;}
IDIOM_FP_INLINE double idiom_fp_neg(double x) {return -x;}
IDIOM_FP_INLINE const char *idiom_text_from_real(double x) {
    char text[64];
    int n=snprintf(text,sizeof text,"%.15g",x);
    if (n<0 || (size_t)n>=sizeof text) idiom_panic("real formatting failed");
    char *copy=idiom_alloc((size_t)n+1);
    memcpy(copy,text,(size_t)n+1);
    return copy;
}
IDIOM_FP_INLINE void idiom_show_real(double x) {printf("%.15g\n",x);}
IDIOM_FP_INLINE double idiom_fp_sin(double x) {return idiom_fp_checked(sin(x));}
IDIOM_FP_INLINE double idiom_fp_cos(double x) {return idiom_fp_checked(cos(x));}
IDIOM_FP_INLINE double idiom_fp_tan(double x) {return idiom_fp_checked(tan(x));}
IDIOM_FP_INLINE double idiom_fp_sqrt(double x) {return idiom_fp_checked(sqrt(x));}
IDIOM_FP_INLINE double idiom_fp_cbrt(double x) {return idiom_fp_checked(cbrt(x));}
IDIOM_FP_INLINE double idiom_fp_ln(double x) {return idiom_fp_checked(log(x));}
IDIOM_FP_INLINE double idiom_fp_log10(double x) {return idiom_fp_checked(log10(x));}
IDIOM_FP_INLINE double idiom_fp_exp(double x) {return idiom_fp_checked(exp(x));}
IDIOM_FP_INLINE double idiom_fp_floor(double x) {return idiom_fp_checked(floor(x));}
IDIOM_FP_INLINE double idiom_fp_ceil(double x) {return idiom_fp_checked(ceil(x));}
IDIOM_FP_INLINE double idiom_fp_round(double x) {return idiom_fp_checked(round(x));}
IDIOM_FP_INLINE double idiom_fp_abs(double x) {return idiom_fp_checked(fabs(x));}
IDIOM_FP_INLINE double idiom_fp_add(double x,double y) {return idiom_fp_checked(x+y);}
IDIOM_FP_INLINE double idiom_fp_sub(double x,double y) {return idiom_fp_checked(x-y);}
IDIOM_FP_INLINE double idiom_fp_mul(double x,double y) {return idiom_fp_checked(x*y);}
IDIOM_FP_INLINE double idiom_fp_pow(double x,double y) {return idiom_fp_checked(pow(x,y));}
IDIOM_FP_INLINE bool idiom_fp_eq(double x,double y) {return x==y;}
IDIOM_FP_INLINE bool idiom_fp_ne(double x,double y) {return x!=y;}
IDIOM_FP_INLINE bool idiom_fp_gt(double x,double y) {return x>y;}
IDIOM_FP_INLINE bool idiom_fp_lt(double x,double y) {return x<y;}
IDIOM_FP_INLINE bool idiom_fp_ge(double x,double y) {return x>=y;}
IDIOM_FP_INLINE bool idiom_fp_le(double x,double y) {return x<=y;}
#undef IDIOM_FP_INLINE
int64_t idiom_pow(int64_t base, int64_t exponent){
    if (exponent < 0) idiom_panic("negative integer exponent");
    int64_t result = 1;
    while (exponent) {
        if (exponent & 1) result = idiom_mul(result, base);
        exponent >>= 1;
        if (exponent) base = idiom_mul(base, base);
    }
    return result;
}
int64_t idiom_div(int64_t x, int64_t y){
    if (!y) idiom_panic("division by zero");
    if (x == INT64_MIN && y == -1) idiom_panic("integer overflow");
    return x / y;
}
int64_t idiom_mod(int64_t x, int64_t y){
    if (!y) idiom_panic("division by zero");
    if (x == INT64_MIN && y == -1) idiom_panic("integer overflow");
    return x % y;
}
/* Complete signed-64 decimal formatting including INT64_MIN. */
const char *idiom_text_from_integer(int64_t value){
    char digits[32];
    int len = snprintf(digits, sizeof(digits), "%" PRId64, value);
    if (len < 0 || (size_t)len >= sizeof(digits)) idiom_panic("integer formatting failed");
    char *result = idiom_alloc((size_t)len + 1);
    memcpy(result, digits, (size_t)len + 1);
    return result;
}
int64_t idiom_strlen(const char *s){ return idiom_checked_size(strlen(s)); }
int64_t idiom_byte(const char *s, int64_t offset){
    size_t len = strlen(s);
    if (offset < 0 || (uint64_t)offset >= (uint64_t)len) idiom_panic("string index out of bounds");
    return (unsigned char)s[(size_t)offset];
}
bool idiom_valid_utf8(const unsigned char *p, size_t len);
const char *idiom_slice(const char *s, int64_t start, int64_t count){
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
void idiom_show_int(int64_t x){ printf("%" PRId64 "\n", x); }
void idiom_show_bool(bool x){ puts(x ? "true" : "false"); }
void idiom_show_string(const char *x){ puts(x); }

typedef struct { int64_t *data; size_t len; size_t cap; } idiom_list_int;
typedef struct { const char **data; size_t len; size_t cap; } idiom_list_str;
idiom_list_int idiom_list_int_empty(void){ idiom_list_int s = {0}; return s; }
idiom_list_str idiom_list_str_empty(void){ idiom_list_str s = {0}; return s; }
void idiom_list_int_append(idiom_list_int *s, int64_t item){
    if (s->len == s->cap) {
        size_t cap = s->cap ? s->cap * 2 : 4;
        if (cap < s->cap || cap > SIZE_MAX / sizeof(int64_t)) idiom_panic("list size overflow");
        s->data = s->data ? idiom_resize(s->data, cap * sizeof(int64_t)) : idiom_alloc(cap * sizeof(int64_t));
        s->cap = cap;
    }
    s->data[s->len++] = item;
}
void idiom_list_str_append(idiom_list_str *s, const char *item){
    if (s->len == s->cap) {
        size_t cap = s->cap ? s->cap * 2 : 4;
        if (cap < s->cap || cap > SIZE_MAX / sizeof(const char *)) idiom_panic("list size overflow");
        s->data = s->data ? idiom_resize(s->data, cap * sizeof(const char *)) : idiom_alloc(cap * sizeof(const char *));
        s->cap = cap;
    }
    s->data[s->len++] = item;
}
idiom_list_int idiom_list_int_single(int64_t x){
    idiom_list_int s = idiom_list_int_empty(); idiom_list_int_append(&s, x); return s;
}
idiom_list_str idiom_list_str_single(const char *x){
    idiom_list_str s = idiom_list_str_empty(); idiom_list_str_append(&s, x); return s;
}
idiom_list_int idiom_list_int_copy(idiom_list_int src){
    idiom_list_int s = idiom_list_int_empty();
    if (src.len) {
        if (src.len > SIZE_MAX / sizeof(int64_t)) idiom_panic("list size overflow");
        s.data = idiom_alloc(src.len * sizeof(int64_t));
        memcpy(s.data, src.data, src.len * sizeof(int64_t)); s.len = s.cap = src.len;
    }
    return s;
}
idiom_list_str idiom_list_str_copy(idiom_list_str src){
    idiom_list_str s = idiom_list_str_empty();
    if (src.len) {
        if (src.len > SIZE_MAX / sizeof(const char *)) idiom_panic("list size overflow");
        s.data = idiom_alloc(src.len * sizeof(const char *));
        memcpy(s.data, src.data, src.len * sizeof(const char *)); s.len = s.cap = src.len;
    }
    return s;
}
size_t idiom_check_index(int64_t index, size_t length){
    if (index < 0 || (uint64_t)index >= (uint64_t)length) idiom_panic("list index out of bounds");
    return (size_t)index;
}
void idiom_gc_trace_list_int(const void *slot){
    const idiom_list_int *l = slot; idiom_gc_mark_ptr(l->data);
}
void idiom_gc_trace_list_str(const void *slot){
    const idiom_list_str *l = slot;
    idiom_gc_mark_ptr(l->data);
    for (size_t i = 0; i < l->len; ++i) idiom_gc_mark_ptr(l->data[i]);
}
int64_t idiom_list_int_get(idiom_list_int s, int64_t index){ return s.data[idiom_check_index(index, s.len)]; }
const char *idiom_list_str_get(idiom_list_str s, int64_t index){ return s.data[idiom_check_index(index, s.len)]; }
void idiom_list_int_set(idiom_list_int *s, int64_t index, int64_t value){ s->data[idiom_check_index(index, s->len)] = value; }
void idiom_list_str_set(idiom_list_str *s, int64_t index, const char *value){ s->data[idiom_check_index(index, s->len)] = value; }
/* S0.3: deterministic source-file I/O and Stage-1-friendly growable text buffers.
   Strings remain NUL-terminated UTF-8; binary bytes and NUL are intentionally unsupported.
   Runtime failures are process exit 70 with a deterministic diagnostic. */
#define IDIOM_MAX_FILE_BYTES ((size_t)64 * 1024 * 1024)
typedef struct { char *data; size_t len; size_t cap; } idiom_text_buffer;

bool idiom_valid_utf8(const unsigned char *p, size_t len){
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
void idiom_set_arguments(int argc, char **argv){
    idiom_argc = argc - 1;
    idiom_argv = argv + 1;
    idiom_test_selection = NULL;
}
bool idiom_test_selected(const char *label){
    if (idiom_argc == 2 && !strcmp(idiom_argv[0], "--idiom-test-select")) {
        idiom_test_selection = idiom_argv[1]; idiom_argc = 0;
    }
    return !idiom_test_selection || strcmp(idiom_test_selection, label) == 0;
}
int64_t idiom_argument_count(void){ return (int64_t)idiom_argc; }
const char *idiom_argument(int64_t at){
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
uint64_t idiom_ticket_new(void){
    if (pthread_mutex_lock(&idiom_ticket_lock)) abort();
    uint64_t t = idiom_ticket_next;
    if (!t || t == UINT64_MAX) abort();
    ++idiom_ticket_next;
    if (pthread_mutex_unlock(&idiom_ticket_lock)) abort();
    return t;
}
/* E6 resource-lowering runtime foundation, Linux only. The token is nominal
 * at the C boundary; static linearity is a future compiler obligation.
 * Tokens are context-local, and closed entries remain tombstones so that
 * exception marks never dangle. Linux close is never retried after EINTR. */
typedef struct { uint64_t ticket; } idiom_file_token;
struct idiom_file_resource { uint64_t ticket; int fd; };
bool idiom_file_resource_live(void *opaque){ return ((struct idiom_file_resource *)opaque)->fd >= 0; }
void idiom_file_resource_dispose(void *opaque){
    struct idiom_file_resource *f = opaque;
    if (f->fd >= 0) { int fd = f->fd; f->fd = -1; (void)close(fd); }
    free(f);
}
struct idiom_file_resource *idiom_file_resource_lookup(idiom_file_token token){
    for (struct idiom_resource *r = idiom_context_current()->resources; r; r = r->next) {
        if (r->dispose == idiom_file_resource_dispose) {
            struct idiom_file_resource *f = r->value;
            if (f->ticket == token.ticket && f->fd >= 0) return f;
        }
    }
    idiom_issue_raise("FileResourceFailure", "invalid, foreign or closed file token");
    return NULL;
}
idiom_file_token idiom_file_open_read_scoped(const char *path){
    struct idiom_runtime_context *ctx = idiom_context_current();
    struct idiom_resource *r = calloc(1, sizeof *r);
    struct idiom_file_resource *f = calloc(1, sizeof *f);
    if (!r || !f) { free(r); free(f); idiom_panic("out of memory"); }
    int fd;
    do { fd = open(path, O_RDONLY | O_CLOEXEC); } while (fd < 0 && errno == EINTR);
    if (fd < 0) {
        free(r); free(f);
        idiom_issue_raise("FileResourceFailure", "cannot open file");
        return (idiom_file_token){0};
    }
    f->fd = fd; f->ticket = idiom_ticket_new();
    r->value = f; r->dispose = idiom_file_resource_dispose;
    r->next = ctx->resources; ctx->resources = r;
    return (idiom_file_token){f->ticket};
}
/* Generated native acquisition: the plan, rather than the token binding,
 * determines the permitted slot.  Mark it only after successful open. */
idiom_file_token idiom_file_open_planned(const char *path, uint64_t site){
    if (!site || site > idiom_resource_site_mask()) idiom_panic("invalid acquisition site");
    struct idiom_issue_frame *f = idiom_issue_top;
    if (!f || !f->resource_plan_active || f->resource_exit_checked) idiom_panic("missing resource cleanup plan");
    size_t used = idiom_issue_resource_plan_check(f);
    if (used >= f->resource_plan_count || f->resource_plan[f->resource_plan_count - used - 1] != site)
        idiom_panic("unexpected resource acquisition site");
    idiom_file_token token = idiom_file_open_read_scoped(path);
    idiom_context_current()->resources->planned_site = site;
    return token;
}
/* 0..255 for a byte, -1 for EOF; failure is a typed issue. */
int64_t idiom_file_read_byte_scoped(idiom_file_token token){
    int fd = idiom_file_resource_lookup(token)->fd;
    unsigned char byte;
    ssize_t n;
    do { n = read(fd, &byte, 1); } while (n < 0 && errno == EINTR);
    if (n < 0) { idiom_issue_raise("FileResourceFailure", "cannot read byte"); return -1; }
    return n == 0 ? -1 : (int64_t)byte;
}
/* Runtime transfer invalidates every copy of the source token. The resource
 * remains attached to its original scope; moving across scopes/contexts
 * requires a future compiler-authorized cleanup-plan operation. */
idiom_file_token idiom_file_move_scoped(idiom_file_token token){
    struct idiom_file_resource *f = idiom_file_resource_lookup(token);
    f->ticket = idiom_ticket_new();
    return (idiom_file_token){f->ticket};
}
void idiom_file_close_scoped(idiom_file_token token){
    struct idiom_file_resource *f = idiom_file_resource_lookup(token);
    int fd = f->fd; f->fd = -1; /* consume even if Linux close reports an error */
    if (close(fd)) idiom_issue_raise("FileResourceFailure", "cannot close file");
}
int64_t idiom_file_close_result_scoped(idiom_file_token token){
    idiom_file_close_scoped(token);
    return 0;
}
/* Heap-backed buffers have distinct physical payloads and a distinct C token.
 * The same checked frame plan validates the disposal class and acquisition site.
 * The bounded byte operation reads the first byte; zero-length buffers yield EOF.
 * Buffer failures currently use the existing checked resource issue family. */
typedef struct { uint64_t ticket; } idiom_buffer_token;
struct idiom_buffer_resource { uint64_t ticket; size_t len; unsigned char *data; };
bool idiom_buffer_resource_live(void *opaque){ return ((struct idiom_buffer_resource *)opaque)->data != NULL; }
void idiom_buffer_resource_dispose(void *opaque){
    struct idiom_buffer_resource *b = opaque;
    free(b->data); free(b);
}
struct idiom_buffer_resource *idiom_buffer_resource_lookup(idiom_buffer_token token){
    for (struct idiom_resource *r = idiom_context_current()->resources; r; r = r->next) {
        if (r->dispose == idiom_buffer_resource_dispose) {
            struct idiom_buffer_resource *b = r->value;
            if (b->ticket == token.ticket && b->data) return b;
        }
    }
    idiom_issue_raise("FileResourceFailure", "invalid, foreign or closed buffer token");
    return NULL;
}
idiom_buffer_token idiom_buffer_allocate_planned(int64_t size, uint64_t site){
    uint64_t key = idiom_buffer_plan_key(site);
    struct idiom_issue_frame *f = idiom_issue_top;
    if (!f || !f->resource_plan_active || f->resource_exit_checked) idiom_panic("missing resource cleanup plan");
    size_t used = idiom_issue_resource_plan_check(f);
    if (used >= f->resource_plan_count || f->resource_plan[f->resource_plan_count - used - 1] != key)
        idiom_panic("unexpected resource acquisition site");
    /* Explicit bound avoids unbounded memory commitments; zero-size remains a live token. */
    if (size < 0 || size > INT64_C(16777216)) {
        idiom_issue_raise("FileResourceFailure", "buffer size out of range");
        return (idiom_buffer_token){0};
    }
    struct idiom_resource *r = calloc(1, sizeof *r);
    struct idiom_buffer_resource *b = calloc(1, sizeof *b);
    unsigned char *data = calloc(size ? (size_t)size : 1, 1);
    if (!r || !b || !data) {
        free(r); free(b); free(data);
        idiom_issue_raise("FileResourceFailure", "cannot allocate buffer");
        return (idiom_buffer_token){0};
    }
    b->ticket = idiom_ticket_new(); b->len = (size_t)size; b->data = data;
    r->value = b; r->dispose = idiom_buffer_resource_dispose; r->planned_site = key;
    struct idiom_runtime_context *ctx = idiom_context_current();
    r->next = ctx->resources; ctx->resources = r;
    return (idiom_buffer_token){b->ticket};
}
int64_t idiom_buffer_read_byte_scoped(idiom_buffer_token token){
    struct idiom_buffer_resource *b = idiom_buffer_resource_lookup(token);
    return b->len ? (int64_t)b->data[0] : -1;
}
idiom_buffer_token idiom_buffer_move_scoped(idiom_buffer_token token){
    struct idiom_buffer_resource *b = idiom_buffer_resource_lookup(token);
    b->ticket = idiom_ticket_new();
    return (idiom_buffer_token){b->ticket};
}
int64_t idiom_buffer_close_result_scoped(idiom_buffer_token token){
    struct idiom_buffer_resource *b = idiom_buffer_resource_lookup(token);
    free(b->data); b->data = NULL; b->len = 0;
    return 0;
}
/* User-defined scalar payloads have a distinct token and a checked native
 * destructor callback. The callback is selected by the frame's installed
 * compiler contract, not the binding or acquisition operation. */
typedef struct { uint64_t ticket; } idiom_custom_token;
struct idiom_custom_resource { uint64_t ticket; int64_t payload; bool live; idiom_custom_disposer dispose; void *box; idiom_custom_box_disposer box_dispose; idiom_trace_callback box_trace;
    uint64_t owner_cell, owner_binding, owner_acquisition;
};
/* A stable handle is not an acquisition token. Its physical slot is heap
 * resident, and its current acquisition ticket changes only at commitment. */
typedef struct { uint64_t cell; } idiom_custom_owner;
bool idiom_custom_owner_matches(void *opaque, const struct idiom_issue_frame *f, size_t i){
    const struct idiom_custom_resource *r = opaque;
    if (!f->resource_owner_bindings[i]) return !r->owner_cell && !r->owner_binding && !r->owner_acquisition;
    return r->owner_cell && r->owner_binding == f->resource_owner_bindings[i] &&
        (r->owner_acquisition == (f->resource_plan[i] & idiom_resource_site_mask()) ||
         idiom_custom_replacement_allowed(f, i, r->owner_acquisition));
}
uint64_t idiom_custom_owner_site(void *opaque){ return ((const struct idiom_custom_resource *)opaque)->owner_acquisition; }
void idiom_custom_trace(const void *opaque){
    const struct idiom_custom_resource *r = opaque;
    if (r->live && r->box && r->box_trace) r->box_trace(r->box);
}
bool idiom_custom_box_matches(void *opaque, idiom_custom_box_disposer dispose, idiom_trace_callback trace){
    struct idiom_custom_resource *r = opaque;
    return dispose && trace && !r->dispose && r->box_dispose == dispose && r->box_trace == trace && (r->live == (r->box != NULL));
}
bool idiom_custom_resource_live(void *opaque){ return ((struct idiom_custom_resource *)opaque)->live; }
bool idiom_custom_disposer_matches(void *opaque, idiom_custom_disposer dispose){
    struct idiom_custom_resource *r = opaque;
    return dispose && r->dispose == dispose && !r->box && !r->box_dispose && !r->box_trace;
}
void idiom_custom_resource_release(struct idiom_custom_resource *r){
    if (r->live) {
        /* User callbacks run only in an active language context, never a
         * POSIX TLS destructor or after a valid scope has been unwound. */
        struct idiom_runtime_context *ctx = pthread_getspecific(idiom_context_key);
        if (!ctx || ctx->in_resource_callback) idiom_panic("invalid custom resource callback context");
        r->live = false;
        ctx->in_resource_callback = true;
        if (r->box_dispose) {
            r->box_dispose(r->box);
            free(r->box); r->box = NULL;
        } else r->dispose(r->payload);
        ctx->in_resource_callback = false;
    }
}
void idiom_custom_resource_dispose(void *opaque){
    struct idiom_custom_resource *r = opaque;
    idiom_custom_resource_release(r);
    free(r);
}
struct idiom_custom_resource *idiom_custom_resource_lookup(idiom_custom_token token){
    for (struct idiom_resource *r = idiom_context_current()->resources; r; r = r->next) {
        if (r->dispose == idiom_custom_resource_dispose) {
            struct idiom_custom_resource *v = r->value;
            if (v->ticket == token.ticket && v->live && !v->owner_cell) return v;
        }
    }
    idiom_issue_raise("FileResourceFailure", "invalid, foreign or closed custom token");
    return NULL;
}
idiom_custom_token idiom_custom_acquire_planned(int64_t input, uint64_t site){
    struct idiom_issue_frame *f = idiom_issue_top;
    uint64_t key = idiom_custom_plan_key(site);
    if (!f || !f->resource_plan_active || !f->resource_exit_active || f->resource_exit_checked)
        idiom_panic("missing custom resource cleanup plan");
    size_t used = idiom_issue_resource_plan_check(f);
    if (used >= f->resource_plan_count) idiom_panic("unexpected resource acquisition site");
    size_t i = f->resource_plan_count - used - 1;
    if (f->resource_plan[i] != key || !idiom_custom_slot_valid(f, i) || !f->resource_custom_acquirers[i] || f->resource_transfer_sources[i])
        idiom_panic("unexpected custom resource acquisition site");
    struct idiom_resource *r = calloc(1, sizeof *r);
    struct idiom_custom_resource *v = calloc(1, sizeof *v);
    if (!r || !v) {
        free(r); free(v);
        /* Registration allocation failed before invoking the constructor. */
        idiom_issue_raise("FileResourceFailure", "cannot register custom payload");
        return (idiom_custom_token){0};
    }
    struct idiom_runtime_context *ctx = idiom_context_current();
    if (ctx->in_resource_callback) idiom_panic("nested custom resource acquisition");
    ctx->in_resource_callback = true;
    int64_t payload = f->resource_custom_acquirers[i](input);
    ctx->in_resource_callback = false;
    v->ticket = idiom_ticket_new(); v->payload = payload; v->live = true;
    v->dispose = f->resource_custom_disposers[i];
    r->value = v; r->dispose = idiom_custom_resource_dispose; r->planned_site = key;
    r->next = ctx->resources; ctx->resources = r;
    return (idiom_custom_token){v->ticket};
}
/* The constructor returns a uniquely owned malloc box. Its managed fields
 * are rooted by the registry until the typed disposer has completed. */
idiom_custom_token idiom_custom_box_acquire_planned(int64_t input, uint64_t site){
    struct idiom_issue_frame *f = idiom_issue_top;
    uint64_t key = idiom_custom_plan_key(site);
    if (!f || !f->resource_plan_active || !f->resource_exit_active || f->resource_exit_checked) idiom_panic("missing boxed resource cleanup plan");
    size_t used = idiom_issue_resource_plan_check(f);
    if (used >= f->resource_plan_count) idiom_panic("unexpected boxed resource acquisition site");
    size_t i = f->resource_plan_count - used - 1;
    if (f->resource_plan[i] != key || !idiom_custom_slot_valid(f, i) || !f->resource_box_acquirers[i] || f->resource_transfer_sources[i]) idiom_panic("unexpected boxed resource acquisition site");
    struct idiom_runtime_context *ctx = idiom_context_current();
    if (ctx->in_resource_callback) idiom_panic("nested custom resource acquisition");
    struct idiom_resource *r = calloc(1, sizeof *r);
    struct idiom_custom_resource *v = calloc(1, sizeof *v);
    if (!r || !v) {
        free(r); free(v); idiom_issue_raise("FileResourceFailure", "cannot register boxed payload");
        return (idiom_custom_token){0};
    }
    ctx->in_resource_callback = true;
    void *box = f->resource_box_acquirers[i](input);
    ctx->in_resource_callback = false;
    if (!box) { free(r); free(v); idiom_issue_raise("FileResourceFailure", "cannot acquire boxed payload"); return (idiom_custom_token){0}; }
    v->ticket = idiom_ticket_new(); v->box = box; v->live = true;
    v->box_dispose = f->resource_box_disposers[i]; v->box_trace = f->resource_box_tracers[i];
    r->value = v; r->dispose = idiom_custom_resource_dispose; r->trace = idiom_custom_trace; r->planned_site = key;
    r->next = ctx->resources; ctx->resources = r;
    return (idiom_custom_token){v->ticket};
}
/* The owning lexical frame must be the nearest planned frame; ordinary
 * checked handlers may intervene, but another resource frame may not. */
struct idiom_issue_frame *idiom_custom_owner_frame(void){
    struct idiom_issue_frame *f = idiom_issue_top;
    while (f && !f->resource_plan_active) f = f->previous;
    if (!f || !f->resource_exit_active || f->resource_exit_checked || !f->resource_exact_exception)
        idiom_panic("missing exact owner frame");
    return f;
}
idiom_custom_owner idiom_custom_owner_open_planned(int64_t input, uint64_t binding, uint64_t slot){
    struct idiom_issue_frame *f = idiom_custom_owner_frame();
    uint64_t key = idiom_custom_plan_key(slot);
    size_t i = 0;
    if (f != idiom_issue_top) idiom_panic("owner declaration outside lexical frame");
    for (; i < f->resource_plan_count && f->resource_plan[i] != key; ++i) {}
    if (i == f->resource_plan_count || !binding || f->resource_owner_bindings[i] != binding)
        idiom_panic("owner declaration binding mismatch");
    uint64_t cell = idiom_ticket_new();
    idiom_custom_token token = f->resource_box_acquirers[i] ?
        idiom_custom_box_acquire_planned(input, slot) : idiom_custom_acquire_planned(input, slot);
    struct idiom_resource *r = idiom_context_current()->resources;
    if (!r || r->planned_site != key || r->dispose != idiom_custom_resource_dispose) idiom_panic("missing owner acquisition");
    struct idiom_custom_resource *v = r->value;
    if (!v->live || v->ticket != token.ticket || v->owner_cell) idiom_panic("invalid owner acquisition");
    v->owner_cell = cell; v->owner_binding = binding; v->owner_acquisition = slot;
    return (idiom_custom_owner){cell};
}
struct idiom_custom_resource *idiom_custom_owner_find(idiom_custom_owner owner, uint64_t binding, struct idiom_issue_frame **frame, size_t *slot){
    struct idiom_runtime_context *ctx = idiom_context_current();
    struct idiom_issue_frame *f = idiom_custom_owner_frame();
    if (!owner.cell || !binding || ctx->in_resource_callback) idiom_panic("invalid owner handle");
    (void)idiom_issue_resource_plan_check_from(f, ctx->resources);
    for (struct idiom_resource *r = ctx->resources; r != f->resources; r = r->next) {
        if (r->dispose != idiom_custom_resource_dispose) continue;
        struct idiom_custom_resource *v = r->value;
        if (v->owner_cell != owner.cell) continue;
        if (v->owner_binding != binding) idiom_panic("owner binding mismatch");
        for (size_t i = 0; i < f->resource_plan_count; ++i) {
            if (f->resource_plan[i] == r->planned_site && idiom_custom_owner_matches(v, f, i)) {
                *frame = f; *slot = i; return v;
            }
        }
        idiom_panic("owner slot mismatch");
    }
    idiom_panic("unknown or expired owner cell");
    return NULL;
}
#ifndef IDIOM_CUSTOM_REPLACE_ALLOC
#define IDIOM_CUSTOM_REPLACE_ALLOC(n,s) calloc((n),(s))
#endif
/* Replacement is a transaction. A failed metadata allocation or nullable
 * box constructor preserves all old cell fields and physical liveness.
 * Callbacks cannot collect or raise checked issues. The last step is a
 * non-failing commit to the existing registry node. */
void idiom_custom_owner_replace_planned(idiom_custom_owner owner, uint64_t binding, uint64_t operation, int64_t input){
    struct idiom_issue_frame *f; size_t i;
    struct idiom_custom_resource *v = idiom_custom_owner_find(owner, binding, &f, &i);
    if (!idiom_custom_replacement_allowed(f, i, operation)) idiom_panic("unregistered owner replacement site");
    struct idiom_custom_resource *next = IDIOM_CUSTOM_REPLACE_ALLOC(1, sizeof *next);
    if (!next) { idiom_issue_raise("FileResourceFailure", "cannot stage owner replacement"); return; }
    next->ticket = idiom_ticket_new(); next->owner_cell = v->owner_cell;
    next->owner_binding = binding; next->owner_acquisition = operation;
    next->dispose = f->resource_custom_disposers[i]; next->box_dispose = f->resource_box_disposers[i];
    next->box_trace = f->resource_box_tracers[i];
    struct idiom_runtime_context *ctx = idiom_context_current();
    ctx->in_resource_callback = true;
    if (next->box_dispose) next->box = f->resource_box_acquirers[i](input);
    else next->payload = f->resource_custom_acquirers[i](input);
    ctx->in_resource_callback = false;
    if (next->box_dispose && !next->box) { free(next); idiom_issue_raise("FileResourceFailure", "cannot acquire replacement payload"); return; }
    next->live = true;
    idiom_custom_resource_release(v);
    *v = *next; free(next);
}
int64_t idiom_custom_owner_payload(idiom_custom_owner owner, uint64_t binding){
    struct idiom_issue_frame *f; size_t i;
    struct idiom_custom_resource *v = idiom_custom_owner_find(owner, binding, &f, &i);
    if (!v->live) { idiom_issue_raise("FileResourceFailure", "closed owner cell"); return 0; }
    if (!v->dispose || v->box) idiom_panic("owner scalar payload mismatch");
    return v->payload;
}
const void *idiom_custom_owner_box_payload(idiom_custom_owner owner, uint64_t binding, idiom_trace_callback trace){
    struct idiom_issue_frame *f; size_t i;
    struct idiom_custom_resource *v = idiom_custom_owner_find(owner, binding, &f, &i);
    if (!v->live) { idiom_issue_raise("FileResourceFailure", "closed owner cell"); return NULL; }
    if (!trace || v->box_trace != trace || !v->box) idiom_panic("owner box payload mismatch");
    return v->box;
}
void idiom_custom_owner_close(idiom_custom_owner owner, uint64_t binding){
    struct idiom_issue_frame *f; size_t i;
    struct idiom_custom_resource *v = idiom_custom_owner_find(owner, binding, &f, &i);
    if (!v->live) { idiom_issue_raise("FileResourceFailure", "closed owner cell"); return; }
    idiom_custom_resource_release(v);
}
/* Native emitter uses the existing opaque one-word value representation.
 * The cell capability is not an acquisition ticket and is never passed to
 * ordinary resource-token operations by admitted source. */
idiom_custom_token idiom_custom_owner_open_token(int64_t input, uint64_t binding, uint64_t slot){
    return (idiom_custom_token){idiom_custom_owner_open_planned(input,binding,slot).cell};
}
idiom_custom_token idiom_custom_owner_replace_token(idiom_custom_token token, uint64_t binding, uint64_t operation, int64_t input){
    idiom_custom_owner_replace_planned((idiom_custom_owner){token.ticket},binding,operation,input);
    return token;
}
int64_t idiom_custom_owner_payload_token(idiom_custom_token token, uint64_t binding){
    return idiom_custom_owner_payload((idiom_custom_owner){token.ticket},binding);
}
const void *idiom_custom_owner_box_payload_token(idiom_custom_token token, uint64_t binding, idiom_trace_callback trace){
    return idiom_custom_owner_box_payload((idiom_custom_owner){token.ticket},binding,trace);
}
int64_t idiom_custom_owner_close_token(idiom_custom_token token, uint64_t binding){
    idiom_custom_owner_close((idiom_custom_owner){token.ticket},binding); return 0;
}
const void *idiom_custom_box_payload_scoped(idiom_custom_token token, idiom_trace_callback trace){
    struct idiom_custom_resource *r = idiom_custom_resource_lookup(token);
    if (!trace || r->box_trace != trace || !r->box) idiom_panic("boxed resource payload type mismatch");
    return r->box;
}
int64_t idiom_custom_payload_scoped(idiom_custom_token token){
    struct idiom_custom_resource *r = idiom_custom_resource_lookup(token);
    if (!r->dispose || r->box) idiom_panic("scalar resource payload type mismatch");
    return r->payload;
}
idiom_custom_token idiom_custom_move_scoped(idiom_custom_token token){
    struct idiom_custom_resource *v = idiom_custom_resource_lookup(token);
    v->ticket = idiom_ticket_new();
    return (idiom_custom_token){v->ticket};
}
#ifndef IDIOM_CUSTOM_TRANSFER_ALLOC
#define IDIOM_CUSTOM_TRANSFER_ALLOC(n,s) calloc((n),(s))
#endif
bool idiom_custom_handoff_source(const struct idiom_custom_resource *v, idiom_custom_token token, uint64_t binding){
    return v->live && (binding ? v->owner_cell==token.ticket && v->owner_binding==binding : !v->owner_cell && v->ticket==token.ticket);
}
/* Stage both registration objects before committing. Do not call either
 * resource callback; preserve the old cell history, clear it on the new slot. */
idiom_custom_token idiom_custom_owner_move_planned(idiom_custom_token token, uint64_t binding, uint64_t source_site, uint64_t destination_site){
    struct idiom_issue_frame *f;size_t si;
    struct idiom_custom_resource *src=idiom_custom_owner_find((idiom_custom_owner){token.ticket},binding,&f,&si);
    struct idiom_runtime_context *ctx=idiom_context_current();
    uint64_t sk=idiom_custom_plan_key(source_site),dk=idiom_custom_plan_key(destination_site);
    if(f!=ctx->issue_top||f->resource_plan[si]!=sk)idiom_panic("invalid same-frame owner move source");
    size_t used=idiom_issue_resource_plan_check(f);
    if(used>=f->resource_plan_count)idiom_panic("unexpected same-frame owner move slot");
    size_t di=f->resource_plan_count-used-1;
    if(f->resource_plan[di]!=dk||!f->resource_same_frame_moves[di]||f->resource_transfer_sources[di]!=sk||!idiom_custom_same_contract(f,si,f,di))
        idiom_panic("invalid same-frame owner move destination");
    if(!src->live){idiom_issue_raise("FileResourceFailure","closed owner cell");return (idiom_custom_token){0};}
    struct idiom_resource *r=IDIOM_CUSTOM_TRANSFER_ALLOC(1,sizeof *r);
    struct idiom_custom_resource *v=IDIOM_CUSTOM_TRANSFER_ALLOC(1,sizeof *v);
    if(!r||!v){free(r);free(v);idiom_issue_raise("FileResourceFailure","cannot register moved resource");return (idiom_custom_token){0};}
    *v=*src;v->ticket=idiom_ticket_new();v->owner_cell=0;v->owner_binding=0;v->owner_acquisition=0;
    src->live=false;src->box=NULL;src->payload=0;
    r->value=v;r->dispose=idiom_custom_resource_dispose;r->trace=v->box_trace?idiom_custom_trace:NULL;r->planned_site=dk;
    r->next=ctx->resources;ctx->resources=r;
    return (idiom_custom_token){v->ticket};
}
/* Bounded inward handoff into the direct child planned scope. Source and
 * destination callbacks must agree. Native lowering must additionally prove
 * nominal identity and construct correlated rollback/commit exit vectors. */
idiom_custom_token idiom_custom_transfer_planned_impl(idiom_custom_token token, uint64_t binding, uint64_t source_site, uint64_t destination_site){
    struct idiom_runtime_context *ctx = idiom_context_current();
    struct idiom_issue_frame *child = ctx->issue_top;
    struct idiom_issue_frame *parent = child ? child->previous : NULL;
    if (ctx->in_resource_callback || !child || !parent || !child->resource_plan_active || !parent->resource_plan_active ||
        !child->resource_exit_active || !parent->resource_exit_active || child->resource_exit_checked || parent->resource_exit_checked)
        idiom_panic("invalid custom transfer frames");
    (void)idiom_issue_resource_plan_check_from(parent, child->resources);
    uint64_t src_key = idiom_custom_plan_key(source_site), dst_key = idiom_custom_plan_key(destination_site);
    size_t used = idiom_issue_resource_plan_check(child);
    if (used >= child->resource_plan_count) idiom_panic("unexpected transfer site");
    size_t di = child->resource_plan_count - used - 1;
    if (child->resource_plan[di] != dst_key || child->resource_same_frame_moves[di] || !idiom_custom_slot_valid(child, di) || (child->resource_transfer_sources[di] && child->resource_transfer_sources[di] != src_key)) idiom_panic("unexpected transfer site");
    size_t si = 0;
    while (si < parent->resource_plan_count && parent->resource_plan[si] != src_key) ++si;
    if (si == parent->resource_plan_count || !idiom_custom_slot_valid(parent, si) ||
        parent->resource_custom_acquirers[si] != child->resource_custom_acquirers[di] ||
        parent->resource_custom_disposers[si] != child->resource_custom_disposers[di] ||
        parent->resource_box_acquirers[si] != child->resource_box_acquirers[di] ||
        parent->resource_box_disposers[si] != child->resource_box_disposers[di] ||
        parent->resource_box_tracers[si] != child->resource_box_tracers[di]) idiom_panic("custom transfer contract mismatch");
    struct idiom_custom_resource *src = NULL;
    for (struct idiom_resource *r = child->resources; r != parent->resources; r = r->next) {
        if (!r) idiom_panic("invalid parent transfer boundary");
        if (r->planned_site == src_key && r->dispose == idiom_custom_resource_dispose) {
            struct idiom_custom_resource *v = r->value;
            if (idiom_custom_handoff_source(v,token,binding)) {
                if (parent->resource_box_acquirers[si] ?
                    (r->trace != idiom_custom_trace || !idiom_custom_box_matches(v, parent->resource_box_disposers[si], parent->resource_box_tracers[si])) :
                    (r->trace || !idiom_custom_disposer_matches(v, parent->resource_custom_disposers[si]))) idiom_panic("custom transfer source mismatch");
                if (src) idiom_panic("duplicate transfer owner");
                src = v;
            }
        }
    }
    if (!src) { idiom_issue_raise("FileResourceFailure", "invalid parent transfer owner"); return (idiom_custom_token){0}; }
    struct idiom_resource *r = IDIOM_CUSTOM_TRANSFER_ALLOC(1, sizeof *r);
    struct idiom_custom_resource *v = IDIOM_CUSTOM_TRANSFER_ALLOC(1, sizeof *v);
    if (!r || !v) { free(r); free(v); idiom_issue_raise("FileResourceFailure", "cannot register transferred resource"); return (idiom_custom_token){0}; }
    /* Commit contains no callbacks or allocations. Keep the original typed
     * slot as a consumed tombstone so its exact parent plan remains valid. */
    *v = *src; v->ticket = idiom_ticket_new(); v->owner_cell = 0; v->owner_binding = 0; v->owner_acquisition = 0; src->live = false; src->box = NULL; src->payload = 0;
    r->value = v; r->dispose = idiom_custom_resource_dispose; r->trace = v->box_trace ? idiom_custom_trace : NULL; r->planned_site = dst_key;
    r->next = ctx->resources; ctx->resources = r;
    return (idiom_custom_token){v->ticket};
}
idiom_custom_token idiom_custom_transfer_planned(idiom_custom_token token, uint64_t source_site, uint64_t destination_site){
    return idiom_custom_transfer_planned_impl(token,0,source_site,destination_site);
}
idiom_custom_token idiom_custom_owner_transfer_planned_exact(idiom_custom_token token, uint64_t binding, uint64_t source_site, uint64_t destination_site){
    struct idiom_issue_frame *f=idiom_issue_top;
    uint64_t dest=idiom_custom_plan_key(destination_site),src=idiom_custom_plan_key(source_site);
    if(!binding||!f||!f->resource_plan_active)idiom_panic("missing exact cell transfer plan");
    for(size_t i=0;i<f->resource_plan_count;i++)if(f->resource_plan[i]==dest&&f->resource_transfer_sources[i]==src&&!f->resource_same_frame_moves[i])
        return idiom_custom_transfer_planned_impl(token,binding,source_site,destination_site);
    idiom_panic("missing exact cell transfer plan");return (idiom_custom_token){0};
}
/* Native source lowering always uses this exact, mandatory-plan variant.
 * Older direct C tests may still use the explicitly opt-in transfer API. */
idiom_custom_token idiom_custom_transfer_planned_exact(idiom_custom_token token, uint64_t source_site, uint64_t destination_site){
    struct idiom_issue_frame *f = idiom_issue_top;
    uint64_t dest = idiom_custom_plan_key(destination_site), src = idiom_custom_plan_key(source_site);
    if (!f || !f->resource_plan_active) idiom_panic("missing exact transfer plan");
    for (size_t i = 0; i < f->resource_plan_count; ++i)
        if (f->resource_plan[i] == dest && f->resource_transfer_sources[i] == src && !f->resource_same_frame_moves[i])
            return idiom_custom_transfer_planned(token, source_site, destination_site);
    idiom_panic("missing exact transfer plan");
    return (idiom_custom_token){0};
}
/* Adjacent outward handoff. Source tombstone stays in the child; the
 * new owner is inserted at its boundary. No raw registry marks may survive. */
idiom_custom_token idiom_custom_promote_planned_impl(idiom_custom_token token, uint64_t binding, uint64_t source_site, uint64_t destination_site){
    struct idiom_runtime_context *ctx = idiom_context_current();
    struct idiom_issue_frame *child = ctx->issue_top, *parent = child ? child->previous : NULL;
    if (ctx->in_resource_callback || !child || !parent || !child->resource_plan_active || !parent->resource_plan_active ||
        !child->resource_exit_active || !parent->resource_exit_active || child->resource_exit_checked || parent->resource_exit_checked)
        idiom_panic("invalid custom promotion frames");
    size_t child_count = idiom_issue_resource_plan_check(child);
    size_t used = idiom_issue_resource_plan_check_from(parent, child->resources);
    uint64_t sk = idiom_custom_plan_key(source_site), dk = idiom_custom_plan_key(destination_site);
    if (!child_count || used >= parent->resource_plan_count) idiom_panic("unexpected promotion site");
    size_t di = parent->resource_plan_count - used - 1, si = 0;
    if (parent->resource_plan[di] != dk || parent->resource_transfer_sources[di] != (sk | (UINT64_C(1)<<63)) || !idiom_custom_slot_valid(parent,di))
        idiom_panic("unexpected promotion site");
    while (si < child->resource_plan_count && child->resource_plan[si] != sk) ++si;
    if (si == child->resource_plan_count || !idiom_custom_slot_valid(child,si) ||
        parent->resource_custom_acquirers[di] != child->resource_custom_acquirers[si] ||
        parent->resource_custom_disposers[di] != child->resource_custom_disposers[si] ||
        parent->resource_box_acquirers[di] != child->resource_box_acquirers[si] ||
        parent->resource_box_disposers[di] != child->resource_box_disposers[si] ||
        parent->resource_box_tracers[di] != child->resource_box_tracers[si]) idiom_panic("custom promotion contract mismatch");
    struct idiom_resource **link = &ctx->resources;
    struct idiom_custom_resource *src = NULL;
    while (*link != child->resources) {
        struct idiom_resource *entry = *link;
        if (!entry) idiom_panic("invalid promotion boundary");
        if (entry->planned_site == sk && entry->dispose == idiom_custom_resource_dispose) {
            struct idiom_custom_resource *candidate = entry->value;
            if (idiom_custom_handoff_source(candidate,token,binding)) {
                if (src) idiom_panic("duplicate promotion owner");
                src = candidate;
            }
        }
        link = &entry->next;
    }
    if (!src) { idiom_issue_raise("FileResourceFailure", "invalid child promotion owner"); return (idiom_custom_token){0}; }
    struct idiom_resource *r = IDIOM_CUSTOM_TRANSFER_ALLOC(1, sizeof *r);
    struct idiom_custom_resource *v = IDIOM_CUSTOM_TRANSFER_ALLOC(1, sizeof *v);
    if (!r || !v) { free(r); free(v); idiom_issue_raise("FileResourceFailure", "cannot register promoted resource"); return (idiom_custom_token){0}; }
    *v = *src; v->ticket = idiom_ticket_new(); v->owner_cell = 0; v->owner_binding = 0; v->owner_acquisition = 0; src->live = false; src->box = NULL; src->payload = 0;
    r->value = v; r->dispose = idiom_custom_resource_dispose; r->trace = v->box_trace ? idiom_custom_trace : NULL; r->planned_site = dk;
    r->next = child->resources; *link = r; child->resources = r;
    return (idiom_custom_token){v->ticket};
}
idiom_custom_token idiom_custom_promote_planned(idiom_custom_token token, uint64_t source_site, uint64_t destination_site){
    return idiom_custom_promote_planned_impl(token,0,source_site,destination_site);
}
idiom_custom_token idiom_custom_owner_promote_planned(idiom_custom_token token, uint64_t binding, uint64_t source_site, uint64_t destination_site){
    if(!binding)idiom_panic("missing owner promotion binding");
    return idiom_custom_promote_planned_impl(token,binding,source_site,destination_site);
}
int64_t idiom_custom_close_result_scoped(idiom_custom_token token){
    idiom_custom_resource_release(idiom_custom_resource_lookup(token));
    return 0;
}
/* Internal lowering API: lexical cleanup may not cross the innermost live
 * exception frame's saved resource mark. Validate before destroying anything.
 * Only compiler-generated marks may be used; they are not language values. */
struct idiom_resource *idiom_resource_scope_mark(void){
    return idiom_context_current()->resources;
}
void idiom_resource_scope_restore(struct idiom_resource *mark){
    struct idiom_runtime_context *ctx = idiom_context_current();
    struct idiom_resource *floor = ctx->issue_top ? ctx->issue_top->resources : NULL;
    struct idiom_resource *p = ctx->resources;
    while (p != mark) {
        if (p == floor || !p) idiom_panic("invalid resource scope mark");
        p = p->next;
    }
    idiom_resources_restore(ctx, mark);
}
pid_t idiom_wait_retry(pid_t pid, int *status, int options){
    pid_t got;
    do { got = waitpid(pid, status, options); } while (got < 0 && errno == EINTR);
    return got;
}
/* Cancellation is for the direct child, not a process tree. Always reap.
 * Non-throwing cleanup: unexpected OS failure cannot safely be ignored. */
int idiom_process_reap(struct idiom_process_resource *p, bool cancel, int *status){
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
void idiom_process_dispose(void *opaque){
    struct idiom_process_resource *p = opaque;
    int status = 0;
    if (p->pid > 0 && idiom_process_reap(p, true, &status)) abort();
    free(p);
}
struct idiom_process_resource *idiom_process_lookup(uint64_t ticket){
    for (struct idiom_resource *r = idiom_context_current()->resources; r; r = r->next) {
        if (r->dispose == idiom_process_dispose) {
            struct idiom_process_resource *p = r->value;
            if (p->ticket == ticket && p->pid > 0) return p;
        }
    }
    idiom_issue_raise("ProcessFailure", "invalid or completed process ticket"); return NULL;
}
uint64_t idiom_process_start_scoped(idiom_list_str args){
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
int64_t idiom_process_finish(uint64_t ticket, bool cancel){
    struct idiom_process_resource *p = idiom_process_lookup(ticket);
    int status = 0;
    if (idiom_process_reap(p, cancel, &status)) { idiom_issue_raise("ProcessFailure", "cannot wait for process"); return 0; }
    if (WIFEXITED(status)) return WEXITSTATUS(status);
    if (WIFSIGNALED(status)) return 128 + WTERMSIG(status);
    idiom_issue_raise("ProcessFailure", "unexpected process status"); return 0;
}
int64_t idiom_process_wait_scoped(uint64_t ticket){ return idiom_process_finish(ticket, false); }
int64_t idiom_process_cancel_scoped(uint64_t ticket){ return idiom_process_finish(ticket, true); }
int64_t idiom_process_checked(idiom_list_str args){
    uint64_t t = idiom_process_start_scoped(args);
    int64_t result = idiom_process_wait_scoped(t);
    /* Synchronous entry is the top node and cannot be a saved boundary. */
    struct idiom_runtime_context *ctx = idiom_context_current();
    struct idiom_resource *r = ctx->resources;
    idiom_resources_restore(ctx, r->next);
    return result;
}
const char *idiom_environment_checked(const char *name){
    const char *value = *name && !strchr(name, '=') ? getenv(name) : NULL;
    if (!value) { idiom_issue_raise("EnvironmentFailure", "environment variable unavailable"); return ""; }
    size_t n = strlen(value);
    if (!idiom_valid_utf8((const unsigned char *)value, n)) {
        idiom_issue_raise("EnvironmentFailure", "invalid UTF-8 environment value"); return "";
    }
    char *copy = idiom_alloc(n + 1); memcpy(copy, value, n + 1); return copy;
}
const char *idiom_clock_checked(const char *kind){
    int epoch = !strcmp(kind, "epoch-seconds"), mono = !strcmp(kind, "monotonic");
    if (!epoch && !mono && strcmp(kind, "utc")) { idiom_issue_raise("ClockFailure", "unsupported clock selector"); return ""; }
    struct timespec ts; struct tm utc; char stamp[64];
    if (clock_gettime(mono ? CLOCK_MONOTONIC : CLOCK_REALTIME, &ts)) {
        idiom_issue_raise("ClockFailure", mono ? "cannot read monotonic clock" : "cannot read UTC clock"); return "";
    }
    if (epoch || mono) {
        int n = mono ? snprintf(stamp, sizeof stamp, "%" PRIdMAX ".%09ld", (intmax_t)ts.tv_sec, ts.tv_nsec)
                     : snprintf(stamp, sizeof stamp, "%" PRIdMAX, (intmax_t)ts.tv_sec);
        if (n < 0 || (size_t)n >= sizeof stamp) { idiom_issue_raise("ClockFailure", "cannot format clock"); return ""; }
    } else if (!gmtime_r(&ts.tv_sec, &utc) || !strftime(stamp, sizeof stamp, "%Y-%m-%dT%H:%M:%SZ", &utc)) {
        idiom_issue_raise("ClockFailure", "cannot read UTC clock"); return "";
    }
    size_t n = strlen(stamp); char *copy = idiom_alloc(n + 1); memcpy(copy, stamp, n + 1); return copy;
}
idiom_text_buffer idiom_buffer_empty(void){
    idiom_text_buffer b = {NULL, 0, 0}; return b;
}
void idiom_buffer_reserve(idiom_text_buffer *b, size_t target){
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
void idiom_buffer_append_n(idiom_text_buffer *b, const char *s, size_t n){
    if (n > IDIOM_MAX_FILE_BYTES - b->len) idiom_panic("text buffer too large");
    idiom_buffer_reserve(b, b->len + n + 1);
    /* memmove is defined even if appending from a prior buffer snapshot. */
    memmove(b->data + b->len, s, n);
    b->len += n;
    b->data[b->len] = '\0';
}
void idiom_buffer_append(idiom_text_buffer *b, const char *s){
    idiom_buffer_append_n(b, s, strlen(s));
}
const char *idiom_buffer_contents(idiom_text_buffer *b){
    char *copy = idiom_alloc(b->len + 1);
    if (b->len) memcpy(copy, b->data, b->len);
    copy[b->len] = '\0';
    return copy;
}
/* Explicit bounded scratch memory: reset the uniquely owned buffer and free
   its backing allocation immediately, not at process exit. Snapshot strings
   returned by contents-of are independent and remain valid. */
void idiom_gc_trace_buffer(const void *slot){
    const idiom_text_buffer *b = slot;
    idiom_gc_mark_ptr(b->data);
}
void idiom_buffer_clear(idiom_text_buffer *b){
    idiom_free_owned(b->data);
    b->data = NULL;
    b->len = 0;
    b->cap = 0;
}
const char *idiom_text_from_byte(int64_t n){
    if (n < 1 || n > 127) idiom_panic("text byte must be ASCII 1..127");
    char *s = idiom_alloc(2);
    s[0] = (char)n; s[1] = '\0';
    return s;
}
void idiom_io_failure(bool checked, const char *name, const char *reason){
    if (checked) idiom_issue_raise(name, reason);
    idiom_panic(reason);
}
const char *idiom_read_file_mode(const char *path, bool checked){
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
const char *idiom_read_file(const char *path){ return idiom_read_file_mode(path, false); }
const char *idiom_read_file_checked(const char *path){ return idiom_read_file_mode(path, true); }
void idiom_write_file_mode(const char *path, const char *content, bool checked){
    FILE *f = fopen(path, "wb");
    if (!f) idiom_io_failure(checked, "FileWriteFailure", "cannot write file");
    size_t len = strlen(content);
    bool failed = len && fwrite(content, 1, len, f) != len;
    if (fclose(f)) failed = true;
    if (failed) idiom_io_failure(checked, "FileWriteFailure", "cannot write file");
}
void idiom_write_file(const char *path, const char *content){ idiom_write_file_mode(path, content, false); }
void idiom_write_file_checked(const char *path, const char *content){ idiom_write_file_mode(path, content, true); }
/* R38 checked binary whole-file write. All validation precedes open/truncate.
 * No allocation or raising between successful open and the one close.
 * A failed write can leave a partial file; success is not an fsync promise. */
void idiom_write_bytes_checked(const char *path, idiom_list_int content){
    unsigned char bytes[4096];
    if (content.len > sizeof bytes) {
        idiom_io_failure(true, "FileWriteFailure", "binary write limit exceeded");
        return;
    }
    for (size_t i = 0; i < content.len; ++i) {
        if (content.data[i] < 0 || content.data[i] > 255) {
            idiom_io_failure(true, "FileWriteFailure", "binary write byte out of range");
            return;
        }
        bytes[i] = (unsigned char)content.data[i];
    }
    int fd;
    do { fd = open(path, O_WRONLY | O_CREAT | O_TRUNC | O_CLOEXEC, 0666); }
    while (fd < 0 && errno == EINTR);
    if (fd < 0) {
        idiom_io_failure(true, "FileWriteFailure", "cannot open binary output");
        return;
    }
    size_t used = 0;
    bool failed = false;
    while (used < content.len) {
        ssize_t n = write(fd, bytes + used, content.len - used);
        if (n < 0 && errno == EINTR) continue;
        if (n <= 0) { failed = true; break; }
        used += (size_t)n;
    }
    if (close(fd)) failed = true; /* Linux: do not retry close after EINTR. */
    if (failed) idiom_io_failure(true, "FileWriteFailure", "cannot write binary output");
}
bool idiom_file_exists(const char *path){
    FILE *f = fopen(path, "rb");
    if (!f) return false;
    if (fclose(f)) idiom_panic("cannot read file");
    return true;
}


/* E1: independently owned, typed boolean lists. */
typedef struct { bool *data; size_t len; size_t cap; } idiom_list_bool;
idiom_list_bool idiom_list_bool_empty(void){ idiom_list_bool s = {0}; return s; }
void idiom_list_bool_append(idiom_list_bool *s, bool item){
    if (s->len == s->cap) {
        size_t cap = s->cap ? s->cap * 2 : 4;
        if (cap < s->cap || cap > SIZE_MAX / sizeof(bool)) idiom_panic("list size overflow");
        s->data = s->data ? idiom_resize(s->data, cap * sizeof(bool)) : idiom_alloc(cap * sizeof(bool));
        s->cap = cap;
    }
    s->data[s->len++] = item;
}
idiom_list_bool idiom_list_bool_single(bool x){
    idiom_list_bool s = idiom_list_bool_empty(); idiom_list_bool_append(&s, x); return s;
}
idiom_list_bool idiom_list_bool_copy(idiom_list_bool src){
    idiom_list_bool s = idiom_list_bool_empty();
    if (src.len) {
        if (src.len > SIZE_MAX / sizeof(bool)) idiom_panic("list size overflow");
        s.data = idiom_alloc(src.len * sizeof(bool));
        memcpy(s.data, src.data, src.len * sizeof(bool)); s.len = s.cap = src.len;
    }
    return s;
}
bool idiom_list_bool_get(idiom_list_bool s, int64_t index){ return s.data[idiom_check_index(index, s.len)]; }
void idiom_list_bool_set(idiom_list_bool *s, int64_t index, bool value){ s->data[idiom_check_index(index, s->len)] = value; }
void idiom_gc_trace_list_bool(const void *slot){ const idiom_list_bool *l=slot; idiom_gc_mark_ptr(l->data); }

/* E1B: interpolation values and depth-two lists of scalar leaves. */
const char *idiom_interp_concat(const char *a,const char *b){
    size_t na=strlen(a),nb=strlen(b);
    if(na==SIZE_MAX || nb>SIZE_MAX-na-1)idiom_panic("text size overflow");
    char *out=idiom_alloc(na+nb+1);memcpy(out,a,na);memcpy(out+na,b,nb+1);return out;
}
#define IDIOM_NESTED_LIST(TAG, INNER, COPY, TRACE) \
 typedef struct { INNER *data; size_t len; size_t cap; } idiom_list_list_##TAG; \
 idiom_list_list_##TAG idiom_list_list_##TAG##_empty(void) { idiom_list_list_##TAG s={0};return s; } \
 void idiom_list_list_##TAG##_append(idiom_list_list_##TAG *s,INNER value) { \
   if(s->len==s->cap){size_t cap=s->cap?s->cap*2:4; \
      if(cap<s->cap || cap>SIZE_MAX/sizeof(INNER))idiom_panic("list size overflow"); \
      s->data=s->data?idiom_resize(s->data,cap*sizeof(INNER)):idiom_alloc(cap*sizeof(INNER));s->cap=cap;} \
   s->data[s->len++]=COPY(value); } \
 idiom_list_list_##TAG idiom_list_list_##TAG##_single(INNER value){idiom_list_list_##TAG s=idiom_list_list_##TAG##_empty();idiom_list_list_##TAG##_append(&s,value);return s;} \
 idiom_list_list_##TAG idiom_list_list_##TAG##_copy(idiom_list_list_##TAG src){idiom_list_list_##TAG s=idiom_list_list_##TAG##_empty();for(size_t i=0;i<src.len;++i)idiom_list_list_##TAG##_append(&s,src.data[i]);return s;} \
 INNER idiom_list_list_##TAG##_get(idiom_list_list_##TAG s,int64_t i){return s.data[idiom_check_index(i,s.len)];} \
 void idiom_list_list_##TAG##_set(idiom_list_list_##TAG *s,int64_t i,INNER value){size_t pos=idiom_check_index(i,s->len);s->data[pos]=COPY(value);} \
 void idiom_gc_trace_list_list_##TAG(const void *slot){const idiom_list_list_##TAG *s=slot;idiom_gc_mark_ptr(s->data);for(size_t i=0;i<s->len;++i)TRACE(&s->data[i]);}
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
bool idiom_lang_task_requested(struct idiom_lang_task_control *control){
    if (!control) return false;
    if (pthread_mutex_lock(&control->lock)) abort();
    bool value = control->cancelled;
    if (pthread_mutex_unlock(&control->lock)) abort();
    return value;
}
void idiom_lang_task_request(struct idiom_lang_task_control *control){
    if (pthread_mutex_lock(&control->lock)) abort();
    control->cancelled = true;
    if (pthread_mutex_unlock(&control->lock)) abort();
}
bool idiom_lang_task_cancelled(void){
    return idiom_lang_task_requested(idiom_context_current()->task_control);
}
void *idiom_lang_task_worker(void *opaque){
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
void idiom_lang_task_dispose(void *opaque){
    struct idiom_lang_task_state *task = opaque;
    if (!task->joined) {
        idiom_lang_task_request(&task->control);
        if (pthread_join(task->thread, NULL)) abort();
    }
    if (pthread_mutex_destroy(&task->control.lock)) abort();
    free(task);
}
/* Keep stack-node identity for saved cleanup marks, but retire joined task
 * payloads immediately. Tombstones never participate in task lookup. */
void idiom_lang_task_tombstone_dispose(void *opaque){ if (opaque) abort(); }
struct idiom_lang_task_state *idiom_lang_task_lookup(int64_t ticket){
    for (struct idiom_resource *r = idiom_context_current()->resources; r; r = r->next) {
        if (r->dispose == idiom_lang_task_dispose) {
            struct idiom_lang_task_state *task = r->value;
            if (task->ticket == ticket && !task->joined) return task;
        }
    }
    idiom_issue_raise("TaskFailure", "invalid, foreign or joined task ticket");
    return NULL;
}
int64_t idiom_lang_task_start(idiom_lang_task_fn callback, int64_t input){
    struct idiom_runtime_context *ctx = idiom_context_current();
    if (!ctx->issue_top) {
        idiom_issue_raise("TaskFailure", "task start requires an active attempt scope");
        return 0;
    }
    size_t count = 0, slots = 0;
    for (struct idiom_resource *r = ctx->resources; r; r = r->next) {
        if (r->dispose == idiom_lang_task_dispose) { ++count; ++slots; }
        else if (r->dispose == idiom_lang_task_tombstone_dispose) ++slots;
    }
    if (slots >= 65536) {
        idiom_issue_raise("TaskFailure", "task cleanup slot limit exceeded");
        return 0;
    }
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
int64_t idiom_lang_task_cancel(int64_t ticket){
    idiom_lang_task_request(&idiom_lang_task_lookup(ticket)->control);
    return 0;
}
int64_t idiom_lang_task_join(int64_t ticket){
    struct idiom_lang_task_state *task = idiom_lang_task_lookup(ticket);
    if (pthread_join(task->thread, NULL)) { idiom_issue_raise("TaskFailure", "cannot join task"); return 0; }
    task->joined = true;
    int64_t result = task->result;
    bool failed = task->failed;
    char diagnostic[sizeof task->diagnostic];
    if (failed) memcpy(diagnostic, task->diagnostic, sizeof diagnostic);
    struct idiom_resource *entry = idiom_context_current()->resources;
    while (entry && !(entry->dispose == idiom_lang_task_dispose && entry->value == task)) entry = entry->next;
    if (!entry) abort();
    entry->dispose = idiom_lang_task_tombstone_dispose;
    entry->value = NULL;
    idiom_lang_task_dispose(task);
    if (failed) { idiom_issue_raise("TaskFailure", diagnostic); return 0; }
    return result;
}
#endif

#ifndef IDIOM_RESOURCE_ABI_IMPL_H
#define IDIOM_RESOURCE_ABI_IMPL_H
/* Include in EXACTLY ONE translation unit, the one owning the existing
 * idiom_stage0_runtime.h TLS. Other objects include only the public ABI. */
#include "idiom_resource_abi.h"
#ifndef IDIOM_RABI_ALLOC
#define IDIOM_RABI_ALLOC(n,s) calloc((n),(s))
#endif
struct idiom_rabi_slot {
    idiom_rabi_type type;
    uint64_t ticket, order;
    void *payload;
    idiom_rabi_disposer dispose;
    idiom_rabi_tracer trace;
    bool view;
    size_t loan_depth;
    uint64_t leases[IDIOM_RABI_MAX_REBORROWS];
};
struct idiom_rabi_state {
    struct idiom_resource node; /* node must be first: old runtime frees node */
    idiom_rabi_frame id, caller;
    size_t count;
    uint64_t sequence;
    size_t result_destination;
    idiom_rabi_type result_type; /* zero for legacy unreserved entry */
    struct idiom_rabi_slot slots[IDIOM_RABI_MAX_SLOTS];
};
static void idiom_rabi_trace_frame(const void *opaque) {
    const struct idiom_rabi_state *f=opaque;
    for (size_t i=0;i<f->count;++i)
        if (f->slots[i].ticket && f->slots[i].trace) f->slots[i].trace(f->slots[i].payload);
}
static void idiom_rabi_drop(struct idiom_rabi_slot *s) {
    void *value = s->payload;
    idiom_rabi_disposer dispose = s->view ? NULL : s->dispose;
    s->view=false;
    bool managed = s->trace != NULL;
    s->loan_depth=0; memset(s->leases,0,sizeof s->leases);
    s->payload=NULL; s->dispose=NULL; s->trace=NULL; s->ticket=0; s->order=0;
    if (dispose && managed) {
        struct idiom_runtime_context *ctx = pthread_getspecific(idiom_context_key);
        if (!ctx || ctx->in_resource_callback) idiom_panic("invalid managed ABI callback context");
        ctx->in_resource_callback=true;
        dispose(value);
        ctx->in_resource_callback=false;
    } else if (dispose) dispose(value);
}
static void idiom_rabi_dispose_frame(void *opaque) {
    struct idiom_rabi_state *f=opaque;
    /* Descending acquisition order even when lexical slots are reused. */
    for (;;) {
        struct idiom_rabi_slot *last=NULL;
        for (size_t i=0;i<f->count;++i)
            if (f->slots[i].ticket && (!last || f->slots[i].order>last->order)) last=&f->slots[i];
        if (!last) break;
        idiom_rabi_drop(last);
    }
}
static struct idiom_rabi_state *idiom_rabi_state_at(struct idiom_resource *node) {
    return node && node->dispose==idiom_rabi_dispose_frame ? node->value : NULL;
}
static struct idiom_rabi_state *idiom_rabi_current(idiom_rabi_frame id) {
    struct idiom_rabi_state *f=idiom_rabi_state_at(idiom_context_current()->resources);
    return f && f->id==id ? f : NULL;
}
static struct idiom_rabi_slot *idiom_rabi_slot_at(struct idiom_rabi_state *f,size_t i,idiom_rabi_type type) {
    return f && i<f->count && type && f->slots[i].type==type ? &f->slots[i] : NULL;
}
static struct idiom_rabi_slot *idiom_rabi_resolve(struct idiom_rabi_state *f,idiom_rabi_owner h,idiom_rabi_type type) {
    struct idiom_rabi_slot *s=idiom_rabi_slot_at(f,h.slot,type);
    return s && f->id==h.frame && h.ticket && s->ticket==h.ticket && s->order==h.generation ? s : NULL;
}
static bool idiom_rabi_types_valid(const idiom_rabi_type *types,size_t n) {
    if (n>IDIOM_RABI_MAX_SLOTS || (n && !types)) return false;
    for (size_t i=0;i<n;++i) if (!types[i]) return false;
    return true;
}
static struct idiom_rabi_state *idiom_rabi_prepare(const idiom_rabi_type *types,size_t n,idiom_rabi_frame parent) {
    struct idiom_rabi_state *f=IDIOM_RABI_ALLOC(1,sizeof *f);
    if (!f) return NULL;
    f->id=idiom_ticket_new(); f->caller=parent; f->count=n;
    f->node.dispose=idiom_rabi_dispose_frame; f->node.value=f; f->node.trace=idiom_rabi_trace_frame;
    for (size_t i=0;i<n;++i) f->slots[i].type=types[i];
    return f;
}
static void idiom_rabi_link(struct idiom_rabi_state *f) {
    struct idiom_runtime_context *ctx=idiom_context_current();
    f->node.next=ctx->resources; ctx->resources=&f->node;
}
static void idiom_rabi_move(struct idiom_rabi_state *to,struct idiom_rabi_slot *dest,struct idiom_rabi_slot *src) {
    /* No allocation, callbacks, or issue dispatch in the commitment region. */
    dest->ticket=src->ticket; dest->payload=src->payload; dest->dispose=src->dispose; dest->trace=src->trace;
    dest->order=++to->sequence;
    src->ticket=0; src->order=0; src->payload=NULL; src->dispose=NULL; src->trace=NULL;
}
static bool idiom_rabi_can_pop(struct idiom_rabi_state *f) {
    for (size_t i=0;i<f->count;++i) if (f->slots[i].loan_depth) return false;
    for (struct idiom_issue_frame *h=idiom_issue_top;h;h=h->previous)
        if (h->resources==&f->node) return false;
    return true;
}
idiom_rabi_status idiom_rabi_open(const idiom_rabi_type *types,size_t count,idiom_rabi_frame *out) {
    if (idiom_context_current()->in_resource_callback) return IDIOM_RABI_INVALID;
    if (!out || !idiom_rabi_types_valid(types,count)) return IDIOM_RABI_INVALID;
    struct idiom_rabi_state *parent=idiom_rabi_state_at(idiom_context_current()->resources);
    struct idiom_rabi_state *f=idiom_rabi_prepare(types,count,parent?parent->id:0);
    if (!f) return IDIOM_RABI_NOMEM;
    idiom_rabi_link(f); *out=f->id; return IDIOM_RABI_OK;
}
idiom_rabi_status idiom_rabi_enter_modes(uint64_t views,idiom_rabi_frame caller,const idiom_rabi_arg *args,size_t argc,
        const idiom_rabi_type *types,size_t count,size_t destination,idiom_rabi_type result_type,idiom_rabi_frame *out) {
    if (idiom_context_current()->in_resource_callback) return IDIOM_RABI_INVALID;
    struct idiom_rabi_state *p=idiom_rabi_current(caller);
    struct idiom_rabi_slot *sources[IDIOM_RABI_MAX_SLOTS];
    if (!p || !out || !idiom_rabi_types_valid(types,count) || argc>count || (argc && !args)) return IDIOM_RABI_INVALID;
    if(argc<64 && (views>>argc))return IDIOM_RABI_INVALID;
    for (size_t i=0;i<argc;++i) {
        if (args[i].type!=types[i]) return IDIOM_RABI_INVALID;
        sources[i]=idiom_rabi_resolve(p,args[i].owner,args[i].type);
        if (!sources[i]) return IDIOM_RABI_INVALID;
        if (sources[i]->loan_depth || (sources[i]->view && !(views&(UINT64_C(1)<<i)))) return IDIOM_RABI_BUSY;
        for (size_t j=0;j<i;++j) if (sources[i]==sources[j]) return IDIOM_RABI_INVALID;
    }
    if (result_type) {
        struct idiom_rabi_slot *d=idiom_rabi_slot_at(p,destination,result_type);
        if (!d) return IDIOM_RABI_INVALID;
        if (p->sequence==UINT64_MAX || d->loan_depth) return IDIOM_RABI_BUSY;
        if (d->ticket) {
            bool consumed=false;
            for (size_t i=0;i<argc;++i) if (sources[i]==d && !(views&(UINT64_C(1)<<i))) consumed=true;
            if (!consumed) return IDIOM_RABI_BUSY;
        }
    }
    struct idiom_rabi_state *f=idiom_rabi_prepare(types,count,caller);
    if (!f) return IDIOM_RABI_NOMEM;
    f->result_destination=destination; f->result_type=result_type;
    idiom_rabi_link(f);
    /* The parent frame is suspended until this child is popped. Only
       consuming arguments transfer their disposer to the new frame. */
    for(size_t i=0;i<argc;i++){
        if(views&(UINT64_C(1)<<i)){
            f->slots[i]=*sources[i];
            f->slots[i].view=true;
            f->slots[i].order=++f->sequence;
        }else idiom_rabi_move(f,&f->slots[i],sources[i]);
    }
    *out=f->id; return IDIOM_RABI_OK;
}
idiom_rabi_status idiom_rabi_enter(idiom_rabi_frame caller,const idiom_rabi_arg *args,size_t argc,
        const idiom_rabi_type *types,size_t count,idiom_rabi_frame *out) {
    return idiom_rabi_enter_modes(0,caller,args,argc,types,count,0,0,out);
}
idiom_rabi_status idiom_rabi_enter_result(idiom_rabi_frame caller,const idiom_rabi_arg *args,size_t argc,
        const idiom_rabi_type *types,size_t count,size_t destination,idiom_rabi_type result_type,idiom_rabi_frame *out) {
    if (!result_type) return IDIOM_RABI_INVALID;
    return idiom_rabi_enter_modes(0,caller,args,argc,types,count,destination,result_type,out);
}
/* Bridge a native acquisition slot to an ABI callee frame. The existing
 * lexical node MUST remain as a tombstone for saved issue marks and plans. */
static idiom_rabi_status idiom_rabi_enter_planned_file_impl(uint64_t ticket,uint64_t site,
        int64_t precommit_origin,int64_t postcommit_origin,bool staged,idiom_rabi_owner *out) {
    struct idiom_runtime_context *ctx=idiom_context_current();
    struct idiom_issue_frame *plan=idiom_issue_top;
    struct idiom_resource *node=ctx->resources;
    if (ctx->in_resource_callback || !out || !ticket || !site || site>idiom_resource_site_mask() ||
        !plan || !plan->resource_plan_active || !plan->resource_exit_active || plan->resource_exit_checked ||
        plan->resource_plan_count!=1 || !plan->resource_exact_exception || plan->resource_exception_origin<0 ||
        !node || node==plan->resources || node->planned_site!=site || node->dispose!=idiom_file_resource_dispose)
        return IDIOM_RABI_INVALID;
    struct idiom_file_resource *src=node->value;
    if (!src || src->ticket!=ticket || src->fd<0) return IDIOM_RABI_INVALID;
    (void)idiom_issue_resource_plan_check(plan);
    /* Both profiles require a normal and an exact postcommit consumed row.
     * The staged profile additionally requires an exact precommit live row. */
    if (staged) {
        if (precommit_origin<0 || postcommit_origin<0 || precommit_origin==postcommit_origin ||
            plan->resource_exception_origin!=precommit_origin) return IDIOM_RABI_INVALID;
        for (struct idiom_issue_frame *f=plan->previous;f;f=f->previous)
            if (f->resource_plan_active && f->resource_exact_exception && !f->resource_exit_checked)
                return IDIOM_RABI_INVALID;
    } else postcommit_origin=plan->resource_exception_origin;
    bool normal=false, exceptional=false, precommit=false;
    for (size_t i=0;i<plan->resource_exit_count;++i) {
        if (plan->resource_exact_owner_sites && plan->resource_exit_owner_sites[i]!=0) continue;
        unsigned state=plan->resource_exit_rows[i];
        unsigned mode=plan->resource_exit_modes[i];
        if (state==4 && mode==0) normal=true;
        if (mode!=1 || strcmp(plan->resource_exit_issues[i],"FileResourceFailure")) continue;
        int64_t origin=plan->resource_exit_origins[i];
        if (state==4 && origin==postcommit_origin) exceptional=true;
        if (state==2 && origin==precommit_origin) precommit=true;
    }
    if (!normal || !exceptional || (staged && !precommit)) return IDIOM_RABI_INVALID;
    const idiom_rabi_type types[]={IDIOM_RABI_FILE_TYPE};
    struct idiom_rabi_state *child=idiom_rabi_prepare(types,1,0);
    if (!child) return IDIOM_RABI_NOMEM;
    struct idiom_file_resource *box=IDIOM_RABI_ALLOC(1,sizeof *box);
    if (!box) { free(child); return IDIOM_RABI_NOMEM; }
    uint64_t new_ticket=idiom_ticket_new();
    struct idiom_rabi_slot *dest=&child->slots[0];
    /* No throwing operations, allocation, or user callbacks after this point. */
    box->fd=src->fd; box->ticket=new_ticket;
    dest->payload=box; dest->dispose=idiom_file_resource_dispose;
    dest->ticket=new_ticket; dest->order=++child->sequence;
    src->fd=-1;
    idiom_rabi_link(child);
    if (staged) plan->resource_exception_origin=postcommit_origin;
    *out=(idiom_rabi_owner){child->id,0,new_ticket,dest->order};
    return IDIOM_RABI_OK;
}
idiom_rabi_status idiom_rabi_enter_planned_file(uint64_t ticket,uint64_t site,idiom_rabi_owner *out) {
    return idiom_rabi_enter_planned_file_impl(ticket,site,0,0,false,out);
}
idiom_rabi_status idiom_rabi_enter_planned_file_staged(uint64_t ticket,uint64_t site,
        int64_t precommit_origin,int64_t postcommit_origin,idiom_rabi_owner *out) {
    return idiom_rabi_enter_planned_file_impl(ticket,site,precommit_origin,postcommit_origin,true,out);
}
/* All-or-nothing lexical-to-ABI entry, independent of argument order. */
idiom_rabi_status idiom_rabi_enter_planned_files_staged(const uint64_t *tickets,
        const uint64_t *sites,size_t count,int64_t precommit_origin,
        int64_t postcommit_origin,idiom_rabi_owner *out) {
    struct idiom_runtime_context *ctx=idiom_context_current();
    struct idiom_issue_frame *plan=idiom_issue_top;
    struct idiom_file_resource *sources[IDIOM_RABI_MAX_SLOTS]={0};
    struct idiom_file_resource *boxes[IDIOM_RABI_MAX_SLOTS]={0};
    idiom_rabi_type types[IDIOM_RABI_MAX_SLOTS];
    if (ctx->in_resource_callback || !tickets || !sites || !out || count<2 ||
        count>IDIOM_RABI_MAX_SLOTS || !plan || !plan->resource_plan_active ||
        !plan->resource_exit_active || plan->resource_exit_checked ||
        !plan->resource_exact_exception || plan->resource_plan_count!=count ||
        precommit_origin<0 || postcommit_origin<0 || precommit_origin==postcommit_origin ||
        plan->resource_exception_origin!=precommit_origin) return IDIOM_RABI_INVALID;
    for (struct idiom_issue_frame *f=plan->previous;f;f=f->previous)
        if (f->resource_plan_active && f->resource_exact_exception && !f->resource_exit_checked)
            return IDIOM_RABI_INVALID;
    /* Prevalidate the exact lexical prefix, rather than invoking a plan-check
     * panic on malformed bridge inputs. No additional nodes are admitted. */
    struct idiom_resource *node=ctx->resources;
    for (size_t j=0;j<count;++j) {
        if (!node || node==plan->resources || !node->planned_site ||
            node->planned_site>idiom_resource_site_mask() ||
            node->planned_site!=plan->resource_plan[j] ||
            node->dispose!=idiom_file_resource_dispose) return IDIOM_RABI_INVALID;
        struct idiom_file_resource *src=node->value;
        if (!src || !src->ticket || src->fd<0) return IDIOM_RABI_INVALID;
        size_t k=0;
        while (k<count && sites[k]!=node->planned_site) ++k;
        if (k==count || sources[k] || tickets[k]!=src->ticket) return IDIOM_RABI_INVALID;
        for (size_t l=0;l<count;++l)
            if (sources[l] && (sources[l]->ticket==src->ticket || sources[l]->fd==src->fd))
                return IDIOM_RABI_INVALID;
        sources[k]=src; types[k]=IDIOM_RABI_FILE_TYPE;
        node=node->next;
    }
    if (node!=plan->resources) return IDIOM_RABI_INVALID;
    for (size_t k=0;k<count;++k) if (!sources[k]) return IDIOM_RABI_INVALID;
    bool normal=false,precommit=false,postcommit=false;
    for (size_t i=0;i<plan->resource_exit_count;++i) {
        bool live=true,consumed=true,plain=true;
        for (size_t j=0;j<count;++j) {
            size_t col=i*count+j;
            live=live && plan->resource_exit_rows[col]==2;
            consumed=consumed && plan->resource_exit_rows[col]==4;
            plain=plain && (!plan->resource_exact_owner_sites || plan->resource_exit_owner_sites[col]==0);
        }
        if (!plain) continue;
        if (consumed && plan->resource_exit_modes[i]==0) normal=true;
        if (plan->resource_exit_modes[i]!=1 || strcmp(plan->resource_exit_issues[i],"FileResourceFailure")) continue;
        if (live && plan->resource_exit_origins[i]==precommit_origin) precommit=true;
        if (consumed && plan->resource_exit_origins[i]==postcommit_origin) postcommit=true;
    }
    if (!normal || !precommit || !postcommit) return IDIOM_RABI_INVALID;
    struct idiom_rabi_state *child=idiom_rabi_prepare(types,count,0);
    if (!child) return IDIOM_RABI_NOMEM;
    for (size_t i=0;i<count;++i) {
        boxes[i]=IDIOM_RABI_ALLOC(1,sizeof *boxes[i]);
        if (!boxes[i]) {
            for (size_t j=0;j<i;++j) free(boxes[j]);
            free(child); return IDIOM_RABI_NOMEM;
        }
    }
    /* Reserve tickets and construct child slots before mutating any owner. */
    for (size_t i=0;i<count;++i) {
        struct idiom_rabi_slot *dest=&child->slots[i];
        boxes[i]->fd=sources[i]->fd; boxes[i]->ticket=idiom_ticket_new();
        dest->payload=boxes[i]; dest->dispose=idiom_file_resource_dispose;
        dest->ticket=boxes[i]->ticket; dest->order=++child->sequence;
    }
    /* Commitment: no allocation, callbacks, or checked issues. Lexical
     * nodes stay in place as tombstones for saved issue frame boundaries. */
    for (size_t i=0;i<count;++i) sources[i]->fd=-1;
    idiom_rabi_link(child);
    plan->resource_exception_origin=postcommit_origin;
    for (size_t i=0;i<count;++i)
        out[i]=(idiom_rabi_owner){child->id,i,child->slots[i].ticket,child->slots[i].order};
    return IDIOM_RABI_OK;
}
idiom_rabi_status idiom_rabi_file_open(idiom_rabi_frame frame,size_t slot,
        const char *path,idiom_rabi_owner *out) {
    if (idiom_context_current()->in_resource_callback || !path || !out) return IDIOM_RABI_INVALID;
    struct idiom_rabi_state *f=idiom_rabi_current(frame);
    struct idiom_rabi_slot *s=idiom_rabi_slot_at(f,slot,IDIOM_RABI_FILE_TYPE);
    if (!s) return IDIOM_RABI_INVALID;
    if (s->ticket || s->loan_depth || f->sequence==UINT64_MAX) return IDIOM_RABI_BUSY;
    struct idiom_file_resource *box=IDIOM_RABI_ALLOC(1,sizeof *box);
    if (!box) return IDIOM_RABI_NOMEM;
    int fd;
    do { fd=open(path,O_RDONLY|O_CLOEXEC); } while(fd<0 && errno==EINTR);
    if (fd<0) { free(box); idiom_issue_raise("FileResourceFailure","cannot open file"); return IDIOM_RABI_INVALID; }
    box->fd=fd; box->ticket=idiom_ticket_new();
    s->payload=box; s->dispose=idiom_file_resource_dispose;
    s->ticket=box->ticket; s->order=++f->sequence;
    *out=(idiom_rabi_owner){frame,slot,s->ticket,s->order};
    return IDIOM_RABI_OK;
}
idiom_rabi_status idiom_rabi_file_read_byte(idiom_rabi_owner owner,int64_t *out) {
    if (idiom_context_current()->in_resource_callback || !out) return IDIOM_RABI_INVALID;
    struct idiom_rabi_slot *s=idiom_rabi_resolve(idiom_rabi_current(owner.frame),owner,IDIOM_RABI_FILE_TYPE);
    if (!s || s->dispose!=idiom_file_resource_dispose || !s->payload) return IDIOM_RABI_INVALID;
    if (s->loan_depth) return IDIOM_RABI_BUSY;
    struct idiom_file_resource *box=s->payload;
    if (box->fd<0 || box->ticket!=owner.ticket) return IDIOM_RABI_INVALID;
    unsigned char byte;
    ssize_t n;
    do { n=read(box->fd,&byte,1); } while(n<0 && errno==EINTR);
    if(n<0) { idiom_issue_raise("FileResourceFailure","cannot read byte"); return IDIOM_RABI_INVALID; }
    *out=n==0?-1:(int64_t)byte;
    return IDIOM_RABI_OK;
}
idiom_rabi_status idiom_rabi_file_close(idiom_rabi_owner owner) {
    if (idiom_context_current()->in_resource_callback) return IDIOM_RABI_INVALID;
    struct idiom_rabi_slot *s=idiom_rabi_resolve(idiom_rabi_current(owner.frame),owner,IDIOM_RABI_FILE_TYPE);
    if (s && s->view) return IDIOM_RABI_BUSY;
    if (!s || s->dispose!=idiom_file_resource_dispose || !s->payload) return IDIOM_RABI_INVALID;
    if (s->loan_depth) return IDIOM_RABI_BUSY;
    struct idiom_file_resource *box=s->payload;
    if (box->fd<0 || box->ticket!=owner.ticket) return IDIOM_RABI_INVALID;
    int fd=box->fd;
    box->fd=-1; /* invalidate payload before disposer; Linux close is never retried */
    idiom_rabi_drop(s); /* clear owner slot and free descriptor box, without closing fd */
    if (close(fd)) { idiom_issue_raise("FileResourceFailure","cannot close file"); return IDIOM_RABI_INVALID; }
    return IDIOM_RABI_OK;
}
idiom_rabi_status idiom_rabi_adopt(idiom_rabi_frame id,size_t slot,idiom_rabi_type type,
        void *payload,idiom_rabi_disposer dispose,idiom_rabi_owner *out) {
    if (idiom_context_current()->in_resource_callback) return IDIOM_RABI_INVALID;
    struct idiom_rabi_state *f=idiom_rabi_current(id);
    struct idiom_rabi_slot *s=idiom_rabi_slot_at(f,slot,type);
    if (!s || !payload || !dispose || !out || type==IDIOM_RABI_FILE_TYPE) return IDIOM_RABI_INVALID;
    if (s->ticket || f->sequence==UINT64_MAX) return IDIOM_RABI_BUSY;
    s->ticket=idiom_ticket_new(); s->order=++f->sequence; s->payload=payload; s->dispose=dispose;
    *out=(idiom_rabi_owner){id,slot,s->ticket,s->order}; return IDIOM_RABI_OK;
}
idiom_rabi_status idiom_rabi_adopt_managed(idiom_rabi_frame id,size_t slot,idiom_rabi_type type,
        void *payload,idiom_rabi_disposer dispose,idiom_rabi_tracer trace,idiom_rabi_owner *out) {
    if (!trace) return IDIOM_RABI_INVALID;
    idiom_rabi_status result=idiom_rabi_adopt(id,slot,type,payload,dispose,out);
    if (result==IDIOM_RABI_OK) idiom_rabi_current(id)->slots[slot].trace=trace;
    return result;
}
idiom_rabi_status idiom_rabi_get(idiom_rabi_frame id,size_t slot,idiom_rabi_type type,idiom_rabi_owner *out) {
    if (idiom_context_current()->in_resource_callback) return IDIOM_RABI_INVALID;
    struct idiom_rabi_slot *s=idiom_rabi_slot_at(idiom_rabi_current(id),slot,type);
    if (!s || !s->ticket || !out) return IDIOM_RABI_INVALID;
    *out=(idiom_rabi_owner){id,slot,s->ticket,s->order}; return IDIOM_RABI_OK;
}
idiom_rabi_status idiom_rabi_release(idiom_rabi_owner owner,idiom_rabi_type type) {
    if (idiom_context_current()->in_resource_callback) return IDIOM_RABI_INVALID;
    struct idiom_rabi_slot *s=idiom_rabi_resolve(idiom_rabi_current(owner.frame),owner,type);
    if (s && s->view) return IDIOM_RABI_BUSY;
    if (!s) return IDIOM_RABI_INVALID;
    if (s->loan_depth) return IDIOM_RABI_BUSY;
    idiom_rabi_drop(s); return IDIOM_RABI_OK;
}
idiom_rabi_status idiom_rabi_finish(idiom_rabi_frame id) {
    if (idiom_context_current()->in_resource_callback) return IDIOM_RABI_INVALID;
    struct idiom_rabi_state *f=idiom_rabi_current(id);
    if (!f) return IDIOM_RABI_INVALID;
    if (!idiom_rabi_can_pop(f)) return IDIOM_RABI_BUSY;
    idiom_resources_restore(idiom_context_current(),f->node.next); return IDIOM_RABI_OK;
}
idiom_rabi_status idiom_rabi_return(idiom_rabi_owner owner,idiom_rabi_type type,
        idiom_rabi_frame caller,size_t destination,idiom_rabi_owner *out) {
    if (idiom_context_current()->in_resource_callback) return IDIOM_RABI_INVALID;
    struct idiom_rabi_state *f=idiom_rabi_current(owner.frame);
    struct idiom_rabi_slot *s=idiom_rabi_resolve(f,owner,type);
    if (s && s->view) return IDIOM_RABI_BUSY;
    if (!s || !out || f->caller!=caller) return IDIOM_RABI_INVALID;
    if (f->result_type && (type!=f->result_type || destination!=f->result_destination)) return IDIOM_RABI_INVALID;
    struct idiom_rabi_state *p=idiom_rabi_state_at(f->node.next);
    if (!p || p->id!=caller) return IDIOM_RABI_INVALID;
    struct idiom_rabi_slot *d=idiom_rabi_slot_at(p,destination,type);
    if (!d) return IDIOM_RABI_INVALID;
    if (d->ticket || p->sequence==UINT64_MAX || !idiom_rabi_can_pop(f)) return IDIOM_RABI_BUSY;
    uint64_t ticket=s->ticket;
    idiom_rabi_move(p,d,s);
    idiom_resources_restore(idiom_context_current(),&p->node);
    *out=(idiom_rabi_owner){caller,destination,ticket,d->order}; return IDIOM_RABI_OK;
}
static struct idiom_rabi_slot *idiom_rabi_active_loan(idiom_rabi_loan loan, idiom_rabi_type type) {
    struct idiom_rabi_slot *s=idiom_rabi_resolve(idiom_rabi_current(loan.owner.frame),loan.owner,type);
    return s && s->loan_depth && loan.lease && s->leases[s->loan_depth-1]==loan.lease ? s : NULL;
}
idiom_rabi_status idiom_rabi_borrow_exclusive(idiom_rabi_owner owner, idiom_rabi_type type, idiom_rabi_loan *out) {
    if (idiom_context_current()->in_resource_callback || !out) return IDIOM_RABI_INVALID;
    struct idiom_rabi_slot *s=idiom_rabi_resolve(idiom_rabi_current(owner.frame),owner,type);
    if (!s) return IDIOM_RABI_INVALID;
    if (s->loan_depth) return IDIOM_RABI_BUSY;
    uint64_t lease=idiom_ticket_new(); s->leases[0]=lease; s->loan_depth=1;
    *out=(idiom_rabi_loan){owner,lease}; return IDIOM_RABI_OK;
}
idiom_rabi_status idiom_rabi_reborrow_exclusive(idiom_rabi_loan parent, idiom_rabi_type type, idiom_rabi_loan *out) {
    if (idiom_context_current()->in_resource_callback || !out) return IDIOM_RABI_INVALID;
    struct idiom_rabi_slot *s=idiom_rabi_active_loan(parent,type);
    if (!s) return IDIOM_RABI_INVALID;
    if (s->loan_depth==IDIOM_RABI_MAX_REBORROWS) return IDIOM_RABI_BUSY;
    uint64_t lease=idiom_ticket_new(); s->leases[s->loan_depth++]=lease;
    *out=(idiom_rabi_loan){parent.owner,lease}; return IDIOM_RABI_OK;
}
idiom_rabi_status idiom_rabi_visit_exclusive(idiom_rabi_loan loan, idiom_rabi_type type, idiom_rabi_visitor visit, void *context) {
    struct idiom_runtime_context *ctx=idiom_context_current();
    if (ctx->in_resource_callback || !visit) return IDIOM_RABI_INVALID;
    struct idiom_rabi_slot *s=idiom_rabi_active_loan(loan,type);
    if (!s) return IDIOM_RABI_INVALID;
    ctx->in_resource_callback=true; visit(s->payload,context); ctx->in_resource_callback=false;
    return IDIOM_RABI_OK;
}
idiom_rabi_status idiom_rabi_end_loan(idiom_rabi_loan loan, idiom_rabi_type type) {
    if (idiom_context_current()->in_resource_callback) return IDIOM_RABI_INVALID;
    struct idiom_rabi_slot *s=idiom_rabi_active_loan(loan,type);
    if (!s) return IDIOM_RABI_INVALID;
    s->leases[--s->loan_depth]=0; return IDIOM_RABI_OK;
}
void idiom_rabi_raise(const char *name,const char *message) {
    idiom_issue_raise(name,message);
    abort();
}
#endif
