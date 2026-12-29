#ifndef IDIOM_STAGE0_RUNTIME_H
#define IDIOM_STAGE0_RUNTIME_H
/* 6AA-2 sandboxed compiler-executable runtime: preserving value semantics with tracked COW. */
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

typedef struct idiom_heap_node { void *ptr; struct idiom_heap_node *next, *prev; unsigned char live, shared, string_len_valid; size_t bytes, jnode_prefix, string_len, prefix_written; unsigned prefix_kind; } idiom_heap_node;
static void idiom_panic(const char *reason) {
    if (!strcmp(reason,"out of memory") || !strcmp(reason,"compiler heap index allocation failed") || !strcmp(reason,"compiler heap index resource limit exceeded")) {
        fputs("IDIOM-S1|S1-LIM004|0|0\n",stderr); exit(2);
    }
    fprintf(stderr, "IDIOM-RUNTIME-ERROR: %s\n", reason); exit(70);
}
static idiom_heap_node *idiom_heap = NULL;
/* 6AA-3 compiler-only allocation registry. Stage0's O(N)-per-resize/free
 * heap walk was quadratic when decoding hundreds of thousands of JSON nodes.
 * An open-addressed pointer index finds allocations in expected O(1). Its
 * tombstones are rebuilt at bounded load. Neither source-language objects
 * nor generated user-program runtime are changed. */
static idiom_heap_node **d6aa3_heap_slots = NULL;
static size_t d6aa3_heap_cap = 0, d6aa3_heap_live = 0, d6aa3_heap_used = 0;
#define D6AA3_DELETED ((idiom_heap_node *)(uintptr_t)1)
static size_t d6aa3_heap_hash(const void *p) {
    uintptr_t v = (uintptr_t)p >> 3;
    v ^= v >> 17;
    v *= (uintptr_t)UINT64_C(0x9e3779b97f4a7c15);
    v ^= v >> 19;
    return (size_t)v;
}
static void d6aa3_heap_rehash(size_t cap) {
    /* Expanded native compiler source crosses the previous 2^21-slot
     * bootstrap index ceiling. Keep a finite 2^22-slot ceiling (32 MiB
     * of pointers on Linux x86-64, excluding the registered objects). */
    if (cap < 1024 || cap > ((size_t)1 << 22) || (cap & (cap-1)))
        idiom_panic("compiler heap index resource limit exceeded");
    idiom_heap_node **new_slots = calloc(cap, sizeof(*new_slots));
    if (!new_slots) idiom_panic("compiler heap index allocation failed");
    for (size_t i=0;i<d6aa3_heap_cap;i++) {
        idiom_heap_node *n=d6aa3_heap_slots[i];
        if (!n || n==D6AA3_DELETED) continue;
        size_t j=d6aa3_heap_hash(n->ptr)&(cap-1);
        while(new_slots[j]) j=(j+1)&(cap-1);
        new_slots[j]=n;
    }
    free(d6aa3_heap_slots);
    d6aa3_heap_slots=new_slots;d6aa3_heap_cap=cap;
    d6aa3_heap_used=d6aa3_heap_live;
}
static idiom_heap_node *d6aa3_heap_find(void *ptr) {
    if (!ptr || !d6aa3_heap_cap) return NULL;
    size_t i=d6aa3_heap_hash(ptr)&(d6aa3_heap_cap-1);
    while(d6aa3_heap_slots[i]) {
        idiom_heap_node *n=d6aa3_heap_slots[i];
        if (n!=D6AA3_DELETED && n->ptr==ptr) return n;
        i=(i+1)&(d6aa3_heap_cap-1);
    }
    return NULL;
}
static void d6aa3_heap_insert(idiom_heap_node *n) {
    if (!d6aa3_heap_cap) d6aa3_heap_rehash(1024);
    if (d6aa3_heap_used >= d6aa3_heap_cap*3/4) {
        size_t cap=(d6aa3_heap_live >= d6aa3_heap_cap/2) ? d6aa3_heap_cap*2 : d6aa3_heap_cap;
        d6aa3_heap_rehash(cap);
    }
    size_t i=d6aa3_heap_hash(n->ptr)&(d6aa3_heap_cap-1);
    size_t tomb=(size_t)-1;
    while(d6aa3_heap_slots[i]) {
        if(d6aa3_heap_slots[i]==D6AA3_DELETED && tomb==(size_t)-1) tomb=i;
        else if(d6aa3_heap_slots[i]!=D6AA3_DELETED && d6aa3_heap_slots[i]->ptr==n->ptr)
            idiom_panic("duplicate compiler heap pointer");
        i=(i+1)&(d6aa3_heap_cap-1);
    }
    if(tomb!=(size_t)-1) i=tomb;
    else d6aa3_heap_used++;
    d6aa3_heap_slots[i]=n;d6aa3_heap_live++;
}
static void d6aa3_heap_remove(void *ptr) {
    if (!d6aa3_heap_cap) idiom_panic("untracked compiler heap pointer");
    size_t i=d6aa3_heap_hash(ptr)&(d6aa3_heap_cap-1);
    while(d6aa3_heap_slots[i]) {
        idiom_heap_node *n=d6aa3_heap_slots[i];
        if(n!=D6AA3_DELETED && n->ptr==ptr) {
            d6aa3_heap_slots[i]=D6AA3_DELETED;d6aa3_heap_live--;return;
        }
        i=(i+1)&(d6aa3_heap_cap-1);
    }
    idiom_panic("untracked compiler heap pointer");
}

/* S0.5D allocation-pressure counters: tracing remains at generated safe points. */
static size_t idiom_gc_pending_bytes = 0;
static size_t idiom_gc_pending_objects = 0;
static void idiom_gc_charge(size_t bytes) {
    if (SIZE_MAX - idiom_gc_pending_bytes < bytes) idiom_gc_pending_bytes = SIZE_MAX;
    else idiom_gc_pending_bytes += bytes;
    if (idiom_gc_pending_objects < SIZE_MAX) ++idiom_gc_pending_objects;
}

static void *idiom_alloc(size_t bytes) {
    void *p = malloc(bytes ? bytes : 1);
    if (!p) idiom_panic("out of memory");
    idiom_heap_node *node = malloc(sizeof(*node));
    if (!node) { free(p); idiom_panic("out of memory"); }
    node->ptr = p; node->live = 0; node->shared = 0; node->jnode_prefix = 0; node->prefix_kind=0; node->prefix_written=0; node->string_len_valid=0; node->string_len=0; node->bytes = bytes ? bytes : 1;
    node->next = idiom_heap;node->prev = NULL;
    if(idiom_heap) idiom_heap->prev=node;
    idiom_heap=node;
    d6aa3_heap_insert(node);
    idiom_gc_charge(node->bytes);
    return p;
}
static bool idiom_has_holds(void);
static void *idiom_resize(void *ptr, size_t bytes) {
    idiom_heap_node *n=d6aa3_heap_find(ptr);
    if(!n || n->prefix_kind) idiom_panic("invalid resize");
    /* A raw held aggregate may contain this backing pointer. Keep the old
       allocation registered until tracing establishes that it is dead. */
    if (idiom_has_holds()) {
        size_t current=bytes?bytes:1;
        void *fresh=idiom_alloc(current);
        memcpy(fresh,ptr,current<n->bytes?current:n->bytes);
        return fresh;
    }
    d6aa3_heap_remove(ptr);
    void *newptr=realloc(ptr,bytes?bytes:1);
    if(!newptr) idiom_panic("out of memory");
    n->ptr=newptr; n->string_len_valid=0;
    size_t current=bytes?bytes:1;
    if(current>n->bytes) idiom_gc_charge(current-n->bytes);
    n->bytes=current;
    d6aa3_heap_insert(n);
    return newptr;
}
/* Remove a tracked heap allocation immediately. Unlike cleanup-at-exit, this
   is safe for uniquely owned text-buffer backing storage only. */
static void idiom_free_owned(void *ptr) {
    if(!ptr) return;
    idiom_heap_node *n=d6aa3_heap_find(ptr);
    if(!n || n->prefix_kind) idiom_panic("invalid owned free");
    /* The caller relinquishes ownership; held views may still trace it. */
    if (idiom_has_holds()) return;
    d6aa3_heap_remove(ptr);
    if(n->prev) n->prev->next=n->next; else idiom_heap=n->next;
    if(n->next) n->next->prev=n->prev;
    free(n->ptr);free(n);
}
/* COW is monotone for a live allocation, not a reused address. */
static int idiom_cow_shared(const void *p) {
    if (!p) return 0;
    idiom_heap_node *n=d6aa3_heap_find((void *)p);
    return n ? n->shared : 1;
}
static void idiom_cow_share(const void *p) {
    if (!p) return;
    idiom_heap_node *n=d6aa3_heap_find((void *)p);
    if (n) n->shared=1;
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
static idiom_gc_root_node *idiom_gc_roots = NULL;
static idiom_gc_root_node *idiom_gc_temps = NULL;
static bool idiom_has_holds(void) { return idiom_gc_temps != NULL; }
/* Bounded compiler-private root/snapshot freelist. Restored roots are no
 * longer live, so reusing their nodes retains exact root scope semantics. */
static idiom_gc_root_node *d6aa3_free_roots = NULL;
static size_t d6aa3_free_count = 0;
static idiom_gc_root_node *d6aa3_get_root(void) {
    if (d6aa3_free_roots) {
        idiom_gc_root_node *n = d6aa3_free_roots;
        d6aa3_free_roots = n->next;
        --d6aa3_free_count;
        return n;
    }
    idiom_gc_root_node *n = malloc(sizeof(*n));
    if (!n) idiom_panic("out of memory");
    return n;
}
static void d6aa3_put_root(idiom_gc_root_node *n) {
    free(n->snapshot);
    n->snapshot = NULL;
    if (d6aa3_free_count >= 8192) {free(n);return;}
    n->next = d6aa3_free_roots;
    d6aa3_free_roots = n;
    ++d6aa3_free_count;
}

static idiom_gc_root_node *idiom_gc_root_mark(void) { return idiom_gc_roots; }
static idiom_gc_root_node *idiom_gc_temp_mark(void) { return idiom_gc_temps; }
static void idiom_gc_root(void *slot, idiom_trace_callback trace) {
    idiom_gc_root_node *n = d6aa3_get_root();
    n->slot = slot; n->trace = trace; n->snapshot = NULL;
    n->next = idiom_gc_roots; idiom_gc_roots = n;
}
static void idiom_gc_hold(const void *slot, size_t size, idiom_trace_callback trace) {
    idiom_gc_root_node *n = d6aa3_get_root();
    n->snapshot = malloc(size ? size : 1);
    if (!n->snapshot) { n->snapshot=NULL; d6aa3_put_root(n); idiom_panic("out of memory"); }
    memcpy(n->snapshot, slot, size);
    n->slot = n->snapshot; n->trace = trace;
    n->next = idiom_gc_temps; idiom_gc_temps = n;
}
static void idiom_gc_root_restore(idiom_gc_root_node *mark) {
    while (idiom_gc_roots != mark) {
        if (!idiom_gc_roots) idiom_panic("invalid GC root scope");
        idiom_gc_root_node *n = idiom_gc_roots;
        idiom_gc_roots = n->next;
        d6aa3_put_root(n);
    }
}
static void idiom_gc_temp_restore(idiom_gc_root_node *mark) {
    while (idiom_gc_temps != mark) {
        if (!idiom_gc_temps) idiom_panic("invalid GC temporary scope");
        idiom_gc_root_node *n = idiom_gc_temps;
        idiom_gc_temps = n->next;
        d6aa3_put_root(n);
    }
}
/* Trace only allocations registered with idiom_alloc. String literals, argv
   storage, and NULL are valid external pointers and deliberately ignored. */
/* Reuse the already-maintained allocation index; no duplicate table. */
static bool idiom_gc_mark_ptr(const void *ptr) {
    idiom_heap_node *n=d6aa3_heap_find((void *)ptr);
    if (!n) return false;
    bool newly_marked=!n->live; n->live=1; return newly_marked;
}
/* Only the pinned typed JNode tracer calls this helper. Lengths of
 * root snapshots can differ, so trace the unvisited prefix, not a mark bit. */
static size_t idiom_gc_jnode_start(const void *ptr, size_t len, size_t width) {
    idiom_heap_node *n=d6aa3_heap_find((void *)ptr);
    if (!n) return 0;
    if (!width || len>n->bytes/width) idiom_panic("invalid JNode trace extent");
    n->live=1;
    size_t start=n->jnode_prefix;
    if (len>start) n->jnode_prefix=len;
    return start<len?start:len;
}

/* Compiler-only semantic prefix vectors. Published prefixes never change. */
#ifdef IDIOM_PREFIX_AUDIT
static unsigned long long pv_copies[3],pv_slots[3],pv_appends[3],pv_grow[3],pv_branch[3],pv_set[3],pv_moved[3],pv_alloc[3];
static void pv_report(void) { for(unsigned i=0;i<3;i++) fprintf(stderr,"PREFIX_AUDIT %u %llu %llu %llu %llu %llu %llu %llu %llu\n",i,pv_copies[i],pv_slots[i],pv_appends[i],pv_grow[i],pv_branch[i],pv_set[i],pv_moved[i],pv_alloc[i]); }
static void pv_register(void) { static int once; if(!once){if(atexit(pv_report)) idiom_panic("audit registration");once=1;} }
#define PV_ADD(a,i,n) (pv_register(), (void)(a[i]+=(unsigned long long)(n)))
#else
#define PV_ADD(a,i,n) ((void)(i), (void)(n))
#endif
static idiom_heap_node *pv_view(const void *ptr,size_t len,size_t cap,size_t width,unsigned kind) {
    if(!ptr) { if(len || cap) idiom_panic("prefix null view"); return NULL; }
    idiom_heap_node *n=d6aa3_heap_find((void *)ptr);
    if(!n || n->prefix_kind!=kind+1 || !width || cap>SIZE_MAX/width || n->bytes!=cap*width || len>n->prefix_written || n->prefix_written>cap) idiom_panic("prefix invalid view");
    return n;
}
static void *pv_fresh(const void *old,size_t len,size_t cap,size_t width,unsigned kind) {
    if(!width || cap>SIZE_MAX/width || len>cap) idiom_panic("list size overflow");
    void *p=idiom_alloc(cap*width); idiom_heap_node *n=d6aa3_heap_find(p);
    n->prefix_kind=kind+1; n->prefix_written=len;
    if(len) memcpy(p,old,len*width);
    PV_ADD(pv_moved,kind,len); PV_ADD(pv_alloc,kind,cap*width); return p;
}
static void *pv_append_space(const void *old,size_t len,size_t *cap,size_t width,unsigned kind) {
    idiom_heap_node *n=pv_view(old,len,*cap,width,kind); PV_ADD(pv_appends,kind,1);
    if(len==*cap || (n && len!=n->prefix_written)) {
        size_t c=*cap;
        if(len==c) { c=c?c*2:4; if(c<=*cap || c>SIZE_MAX/width) idiom_panic("list size overflow"); PV_ADD(pv_grow,kind,1); }
        else { PV_ADD(pv_branch,kind,1); }
        void *p=pv_fresh(old,len,c,width,kind); *cap=c; return p;
    }
    return (void *)old;
}
static void pv_commit(void *p,size_t len,size_t cap,size_t width,unsigned kind) {
    idiom_heap_node *n=d6aa3_heap_find(p);
    if(!n || n->prefix_kind!=kind+1 || cap>SIZE_MAX/width || cap*width!=n->bytes || len!=n->prefix_written+1 || len>cap) idiom_panic("prefix invalid commit");
    n->prefix_written=len;
}
static void *pv_set_space(const void *old,size_t len,size_t cap,size_t width,unsigned kind) {
    (void)pv_view(old,len,cap,width,kind); PV_ADD(pv_set,kind,1); return pv_fresh(old,len,cap,width,kind);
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
static void *idiom_issue_box = NULL;
static size_t idiom_issue_box_size = 0;
static idiom_trace_callback idiom_issue_box_trace = NULL;
static void idiom_gc_collect(void) {
    idiom_gc_pending_bytes = 0;
    idiom_gc_pending_objects = 0;
    for (idiom_heap_node *n = idiom_heap; n; n = n->next) {
        n->live = 0;
        n->jnode_prefix = 0;
    }
    for (idiom_gc_root_node *n = idiom_gc_roots; n; n = n->next) n->trace(n->slot);
    for (idiom_gc_root_node *n = idiom_gc_temps; n; n = n->next) n->trace(n->slot);
    if (idiom_issue_box) {
        idiom_gc_mark_ptr(idiom_issue_box);
        idiom_issue_box_trace(idiom_issue_box);
    }
    idiom_heap_node **cursor = &idiom_heap;
    while (*cursor) {
        idiom_heap_node *n = *cursor;
        if (n->live) { cursor = &n->next; continue; }
        *cursor = n->next;
        if(n->next) n->next->prev=n->prev;
        d6aa3_heap_remove(n->ptr);
        free(n->ptr);
        free(n);
    }
}
/* Amortized tracing, without changes to the static root/lifetime model. */
/* 6AA-3 compiler executable only: postpone repeated full-heap scans while
 * the immutable S1-AST1 JNode tree is being built. Keep a strict cumulative
 * allocation threshold to recover bounded GC under adversarial dense input.
 * Its wrapper is activated only around the pinned scan_tree routine. */
static unsigned d6aa3_scanner_scope = 0;
static void idiom_gc_maybe_collect(void) {
    if (d6aa3_scanner_scope &&
        idiom_gc_pending_bytes < (size_t)(64U * 1024U * 1024U) &&
        idiom_gc_pending_objects < (size_t)180000U) return;
    size_t object_limit=d6aa3_heap_live/8;
    if (object_limit<4096) object_limit=4096;
    if (object_limit>65536) object_limit=65536;
    if (idiom_gc_pending_bytes >= (size_t)8388608 || idiom_gc_pending_objects >= object_limit)
        idiom_gc_collect();
}
static void idiom_cleanup(void) {
    idiom_issue_box = NULL; idiom_issue_box_size = 0; idiom_issue_box_trace = NULL;
    idiom_gc_root_restore(NULL);
    idiom_gc_temp_restore(NULL);
    while (d6aa3_free_roots) {
        idiom_gc_root_node *n=d6aa3_free_roots;
        d6aa3_free_roots=n->next;
        free(n);
    }
    d6aa3_free_count=0;
    free(d6aa3_heap_slots);
    d6aa3_heap_slots=NULL;d6aa3_heap_cap=d6aa3_heap_live=d6aa3_heap_used=0;
    while (idiom_heap) {
        idiom_heap_node *p = idiom_heap;
        idiom_heap = p->next;
        free(p->ptr); free(p);
    }
}
/* E4B synchronous exceptions. The handler lives on the C heap, not in an
 * automatic object whose value could become indeterminate after longjmp.
 * Pending message storage is independent of the GC until recovery copies it. */
struct idiom_issue_frame {
    jmp_buf env;
    idiom_gc_root_node *roots, *temps;
    struct idiom_issue_frame *previous;
};
static struct idiom_issue_frame *idiom_issue_top = NULL;
static const char *idiom_issue_name = NULL;
static char *idiom_issue_message = NULL;
static void idiom_issue_push(void) {
    struct idiom_issue_frame *f = malloc(sizeof(*f));
    if (!f) idiom_panic("out of memory");
    f->roots = idiom_gc_root_mark(); f->temps = idiom_gc_temp_mark();
    f->previous = idiom_issue_top; idiom_issue_top = f;
}
static jmp_buf *idiom_issue_env(void) {
    if (!idiom_issue_top) idiom_panic("missing issue handler");
    return &idiom_issue_top->env;
}
static void idiom_issue_pop(void) {
    if (!idiom_issue_top) idiom_panic("missing issue handler");
    struct idiom_issue_frame *f = idiom_issue_top;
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
static int64_t idiom_pow(int64_t base, int64_t exponent) {
    if (exponent < 0) idiom_panic("negative integer exponent");
    int64_t result = 1;
    while (exponent) {
        if (exponent & 1) result = idiom_mul(result, base);
        exponent >>= 1;
        if (exponent) base = idiom_mul(base, base);
    }
    return result;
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
/* Stage0 strings are immutable; only tracked allocation bases are memoized.
 * Lifetime is that of the allocation node. Reallocation clears the memo.
 * Foreign strings (argv, literals, platform input) remain ordinary strlen.
 */
static size_t compact_string_len(const char *s) {
    idiom_heap_node *n=d6aa3_heap_find((void *)s);
    if(!n) return strlen(s);
    if(!n->string_len_valid) {
        n->string_len=strlen(s);
        n->string_len_valid=1;
    }
    return n->string_len;
}
static int64_t idiom_strlen(const char *s) { return idiom_checked_size(compact_string_len(s)); }
static int64_t idiom_byte(const char *s, int64_t offset) {
    size_t len = compact_string_len(s);
    if (offset < 0 || (uint64_t)offset >= (uint64_t)len) idiom_panic("string index out of bounds");
    return (unsigned char)s[(size_t)offset];
}
static bool idiom_valid_utf8(const unsigned char *p, size_t len);
static const char *idiom_slice(const char *s, int64_t start, int64_t count) {
    size_t len = compact_string_len(s);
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
    if (idiom_cow_shared(s->data)) {
        size_t cap = s->cap ? s->cap : 4;
        if (cap > SIZE_MAX / sizeof(int64_t)) idiom_panic("list size overflow");
        int64_t *buf = idiom_alloc(cap * sizeof(int64_t));
        if (s->len) memcpy(buf, s->data, s->len * sizeof(int64_t));
        s->data = buf; s->cap = cap;
    }
    if (s->len == s->cap) {
        size_t cap = s->cap ? s->cap * 2 : 4;
        if (cap < s->cap || cap > SIZE_MAX / sizeof(int64_t)) idiom_panic("list size overflow");
        s->data = s->data ? idiom_resize(s->data, cap * sizeof(int64_t)) : idiom_alloc(cap * sizeof(int64_t));
        s->cap = cap;
    }
    s->data[s->len++] = item;
}
static void idiom_list_str_append(idiom_list_str *s, const char * value) {
    s->data=pv_append_space(s->data,s->len,&s->cap,sizeof(const char *),0);
    s->data[s->len++]=value; pv_commit(s->data,s->len,s->cap,sizeof(const char *),0);
}
static idiom_list_int idiom_list_int_single(int64_t x) {
    idiom_list_int s = idiom_list_int_empty(); idiom_list_int_append(&s, x); return s;
}
static idiom_list_str idiom_list_str_single(const char *x) {
    idiom_list_str s = idiom_list_str_empty(); idiom_list_str_append(&s, x); return s;
}
static idiom_list_int idiom_list_int_copy(idiom_list_int src) {
    idiom_cow_share(src.data);
    return src;
}
static idiom_list_str idiom_list_str_copy(idiom_list_str src) {
    (void)pv_view(src.data,src.len,src.cap,sizeof(const char *),0);
    PV_ADD(pv_copies,0,1); PV_ADD(pv_slots,0,src.len); return src;
}
static size_t idiom_check_index(int64_t index, size_t length) {
    if (index < 0 || (uint64_t)index >= (uint64_t)length) idiom_panic("list index out of bounds");
    return (size_t)index;
}
static void idiom_gc_trace_list_int(const void *slot) {
    const idiom_list_int *l = slot; idiom_gc_mark_ptr(l->data);
}
static void idiom_gc_trace_list_str(const void *slot) {
    const idiom_list_str *v=slot; (void)pv_view(v->data,v->len,v->cap,sizeof(const char *),0);
    size_t start=idiom_gc_jnode_start(v->data,v->len,sizeof(const char *));
    for(size_t i=start;i<v->len;i++) idiom_gc_trace_string(&v->data[i]);
}
static int64_t idiom_list_int_get(idiom_list_int s, int64_t index) { return s.data[idiom_check_index(index, s.len)]; }
static const char *idiom_list_str_get(idiom_list_str s, int64_t index) { return s.data[idiom_check_index(index, s.len)]; }
static void idiom_list_int_set(idiom_list_int *s, int64_t index, int64_t value) {
    size_t position = idiom_check_index(index, s->len);
    if (idiom_cow_shared(s->data)) {
        if (s->cap > SIZE_MAX / sizeof(int64_t)) idiom_panic("list size overflow");
        int64_t *buf = idiom_alloc(s->cap * sizeof(int64_t));
        if (s->len) memcpy(buf, s->data, s->len * sizeof(int64_t));
        s->data = buf;
    }
    s->data[position] = value;
}
static void idiom_list_str_set(idiom_list_str *s, int64_t idx, const char * value) {
    size_t pos=idiom_check_index(idx,s->len); s->data=pv_set_space(s->data,s->len,s->cap,sizeof(const char *),0); s->data[pos]=value;
}
/* S0.3: deterministic source-file I/O and Stage-1-friendly growable text buffers.
   Strings remain NUL-terminated UTF-8; binary bytes and NUL are intentionally unsupported.
   Runtime failures are process exit 70 with a deterministic diagnostic. */
#define IDIOM_MAX_FILE_BYTES ((size_t)64 * 1024 * 1024)
typedef struct { char *data; size_t len; size_t cap; } idiom_text_buffer;
static int idiom_argc = 0;
static char **idiom_argv = NULL;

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
}
static bool idiom_test_selected(const char *label) {
    static const char *selection = NULL;
    if (idiom_argc == 2 && !strcmp(idiom_argv[0], "--idiom-test-select")) {
        selection = idiom_argv[1]; idiom_argc = 0;
    }
    return !selection || strcmp(selection, label) == 0;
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
static int64_t idiom_process_checked(idiom_list_str args) {
    if (!args.len || args.len > 4096 || !args.data[0][0]) {
        idiom_issue_raise("ProcessFailure", "invalid process argument list"); return 0;
    }
    char **argv = calloc(args.len + 1, sizeof(*argv));
    if (!argv) idiom_panic("out of memory");
    for (size_t i = 0; i < args.len; ++i) argv[i] = (char *)args.data[i];
    pid_t pid;
    int code = posix_spawn(&pid, argv[0], NULL, NULL, argv, environ);
    free(argv);
    if (code) { idiom_issue_raise("ProcessFailure", "cannot start process"); return 0; }
    int status;
    pid_t got;
    do { got = waitpid(pid, &status, 0); } while (got < 0 && errno == EINTR);
    if (got != pid) { idiom_issue_raise("ProcessFailure", "cannot wait for process"); return 0; }
    if (WIFEXITED(status)) return WEXITSTATUS(status);
    if (WIFSIGNALED(status)) return 128 + WTERMSIG(status);
    idiom_issue_raise("ProcessFailure", "unexpected process status"); return 0;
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
    /* Scanner uses ASCII byte text as immutable values. Pool these tiny
     * constants in the compiler executable instead of allocating millions
     * of independent two-byte heap objects. */
    static char ascii[128][2];
    if (!ascii[1][0]) for (int i=1;i<128;i++) {ascii[i][0]=(char)i;ascii[i][1]=0;}
    return ascii[n];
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
#endif
