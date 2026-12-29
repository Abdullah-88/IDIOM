#define _POSIX_C_SOURCE 200809L
#include <stdlib.h>
static int allocation_failure;
static void *transfer_alloc(size_t count,size_t size) {
    if (allocation_failure && --allocation_failure==0) return NULL;
    return calloc(count,size);
}
#define IDIOM_CUSTOM_TRANSFER_ALLOC(n,s) transfer_alloc((n),(s))
#include "idiom_resource_abi_impl.h"
#include <assert.h>
extern idiom_rabi_status managed_relay(idiom_rabi_frame parent, idiom_rabi_owner owner, bool exceptional, void (*safe_point)(void), idiom_rabi_owner *result);
/* No ordinary GC root points at these managed strings. The registry is the
 * only owner of the box and its tracer is the only way to mark the strings. */
struct payload { char *a, *b; int64_t id; };
static size_t built, dropped;
static int64_t last;
static bool heap_contains(const void *p) {
    for (idiom_heap_node *n=idiom_heap;n;n=n->next) if(n->ptr==p) return true;
    return false;
}
static void trace(const void *opaque) {
    const struct payload *p=opaque;
    idiom_gc_mark_ptr(p->a); idiom_gc_mark_ptr(p->b);
}
static void wrong_trace(const void *opaque) { (void)opaque; }
static void *make(int64_t id) {
    if (id<0) return NULL;
    struct payload *p=malloc(sizeof *p); assert(p);
    p->id=id; p->a=idiom_alloc(6); p->b=idiom_alloc(6);
    memcpy(p->a,"alpha",6); memcpy(p->b,"bravo",6); ++built;
    return p;
}
static void drop(void *opaque) {
    struct payload *p=opaque;
    assert(heap_contains(p->a) && heap_contains(p->b));
    assert(!strcmp(p->a,"alpha") && !strcmp(p->b,"bravo"));
    last=p->id; ++dropped;
}
static void abi_drop(void *opaque) { drop(opaque); free(opaque); }
static int64_t scalar_make(int64_t n) { return n; }
static void scalar_drop(int64_t n) { last=n; ++dropped; }
static void box_plan(uint64_t site, unsigned char normal, unsigned char exception, int64_t origin) {
    idiom_issue_push();
    idiom_issue_resource_plan((const uint64_t[]){idiom_custom_plan_key(site)},1);
    idiom_issue_custom_box_plan(site,make,drop,trace);
    idiom_issue_resource_exit_plan((const unsigned char[]){normal,exception},(const int64_t[]){0,origin},(const unsigned char[]){0,1},2);
    idiom_issue_resource_exact_exception((const char *const[]){"","FileResourceFailure"},2);
}
static void single_normal(void) {
    box_plan(1,4,1,11);
    idiom_custom_token a=idiom_custom_box_acquire_planned(41,1);
    const struct payload *p=idiom_custom_box_payload_scoped(a,trace);
    char *a_ptr=p->a,*b_ptr=p->b;
    idiom_gc_collect(); assert(heap_contains(a_ptr)&&heap_contains(b_ptr));
    a=idiom_custom_move_scoped(a);
    idiom_gc_collect(); assert(heap_contains(a_ptr)&&heap_contains(b_ptr));
    idiom_custom_close_result_scoped(a); assert(last==41);
    idiom_gc_collect(); assert(!heap_contains(a_ptr)&&!heap_contains(b_ptr));
    idiom_issue_pop();
}
static void inward(bool exceptional) {
    box_plan(1,4,2,11);
    idiom_custom_token parent=idiom_custom_box_acquire_planned(42,1);
    box_plan(2,2,2,12);
    if (setjmp(*idiom_issue_env())==0) {
        idiom_custom_token child=idiom_custom_transfer_planned(parent,1,2);
        assert(child.ticket!=parent.ticket);
        idiom_gc_collect();
        assert(((const struct payload *)idiom_custom_box_payload_scoped(child,trace))->id==42);
        if(exceptional) { idiom_issue_note_origin(idiom_issue_top->previous,12); idiom_issue_raise("FileResourceFailure","after commit"); }
        idiom_issue_pop();
    } else {
        assert(exceptional && !strcmp(idiom_issue_name,"FileResourceFailure"));
        (void)idiom_issue_take("FileResourceFailure");
    }
    idiom_issue_pop(); assert(last==42); idiom_gc_collect();
}
static void rollback(int fault) {
    box_plan(1,2,2,11);
    idiom_custom_token parent=idiom_custom_box_acquire_planned(43,1);
    box_plan(2,2,1,12);
    if(setjmp(*idiom_issue_env())==0) {
        idiom_issue_note_origin(idiom_issue_top->previous,12);
        allocation_failure=fault;
        (void)idiom_custom_transfer_planned(fault ? parent : (idiom_custom_token){0},1,2); abort();
    }
    (void)idiom_issue_take("FileResourceFailure"); allocation_failure=0;
    idiom_gc_collect(); assert(((const struct payload *)idiom_custom_box_payload_scoped(parent,trace))->id==43);
    idiom_issue_pop(); assert(last==43); idiom_gc_collect();
}
static void acquisition_failure(void) {
    box_plan(1,2,1,11);
    if(setjmp(*idiom_issue_env())==0) {
        idiom_issue_note_origin(NULL,11);
        (void)idiom_custom_box_acquire_planned(-1,1); abort();
    }
    (void)idiom_issue_take("FileResourceFailure");
}
static void abi_transfer(bool exceptional) {
    const idiom_rabi_type types[]={17,17};
    idiom_rabi_frame parent; idiom_rabi_owner a;
    assert(idiom_rabi_open(types,2,&parent)==IDIOM_RABI_OK);
    struct payload *p=make(44); char *a_ptr=p->a,*b_ptr=p->b;
    assert(idiom_rabi_adopt_managed(parent,0,17,p,abi_drop,trace,&a)==IDIOM_RABI_OK);
    idiom_gc_collect(); assert(heap_contains(a_ptr)&&heap_contains(b_ptr));
    idiom_issue_push();
    if(setjmp(*idiom_issue_env())==0) {
        idiom_rabi_owner returned;
        assert(managed_relay(parent,a,exceptional,idiom_gc_collect,&returned)==IDIOM_RABI_OK);
        assert(returned.ticket==a.ticket);
        idiom_gc_collect(); assert(heap_contains(a_ptr)&&heap_contains(b_ptr));
        idiom_issue_pop();
        assert(idiom_rabi_release(returned,17)==IDIOM_RABI_OK);
    } else {
        assert(exceptional); (void)idiom_issue_take("FileResourceFailure");
    }
    assert(idiom_rabi_release(a,17)==IDIOM_RABI_INVALID);
    assert(idiom_rabi_finish(parent)==IDIOM_RABI_OK);
    idiom_gc_collect(); assert(!heap_contains(a_ptr)&&!heap_contains(b_ptr)); assert(last==44);
}
static void mixed(void) {
    idiom_issue_push();
    idiom_issue_resource_plan((const uint64_t[]){idiom_custom_plan_key(2),idiom_custom_plan_key(1)},2);
    idiom_issue_custom_plan(1,scalar_make,scalar_drop); idiom_issue_custom_box_plan(2,make,drop,trace);
    idiom_issue_resource_exit_plan((const unsigned char[]){2,2},(const int64_t[]){0},(const unsigned char[]){0},1);
    idiom_issue_resource_exact_exception((const char *const[]){""},1);
    (void)idiom_custom_acquire_planned(45,1); (void)idiom_custom_box_acquire_planned(46,2);
    idiom_gc_collect(); idiom_issue_pop(); assert(last==45); idiom_gc_collect();
}
int main(int argc,char **argv) {
    if(argc>1) {
        if(!strcmp(argv[1],"duplicate")) {
            idiom_issue_push(); idiom_issue_resource_plan((const uint64_t[]){idiom_custom_plan_key(1)},1);
            idiom_issue_custom_plan(1,scalar_make,scalar_drop); idiom_issue_custom_box_plan(1,make,drop,trace);
        } else if(!strcmp(argv[1],"missing")) {
            idiom_issue_push(); idiom_issue_resource_plan((const uint64_t[]){idiom_custom_plan_key(1)},1);
            idiom_issue_resource_exit_plan((const unsigned char[]){2},(const int64_t[]){0},(const unsigned char[]){0},1);
        } else if(!strcmp(argv[1],"scalar")) {
            box_plan(1,2,1,11); (void)idiom_custom_payload_scoped(idiom_custom_box_acquire_planned(1,1));
        } else if(!strcmp(argv[1],"wrong-trace")) {
            box_plan(1,2,1,11); (void)idiom_custom_box_payload_scoped(idiom_custom_box_acquire_planned(1,1),wrong_trace);
        } else if(!strcmp(argv[1],"corrupt-trace")) {
            box_plan(1,2,1,11); (void)idiom_custom_box_acquire_planned(1,1);
            ((struct idiom_custom_resource *)idiom_context_current()->resources->value)->box_trace=wrong_trace; idiom_issue_pop();
        } else if(!strcmp(argv[1],"wrong-origin")) {
            box_plan(1,2,1,11); if(setjmp(*idiom_issue_env())==0) { idiom_issue_note_origin(NULL,99); (void)idiom_custom_box_acquire_planned(-1,1); }
        } else if(!strcmp(argv[1],"wrong-contract")) {
            box_plan(1,2,1,11); idiom_custom_token p=idiom_custom_box_acquire_planned(1,1);
            idiom_issue_push(); idiom_issue_resource_plan((const uint64_t[]){idiom_custom_plan_key(2)},1);
            idiom_issue_custom_box_plan(2,make,drop,wrong_trace);
            idiom_issue_resource_exit_plan((const unsigned char[]){2},(const int64_t[]){0},(const unsigned char[]){0},1);
            (void)idiom_custom_transfer_planned(p,1,2);
        } else return 4;
        return 3;
    }
    for(size_t i=0;i<200;++i) {
        single_normal(); inward(false); inward(true); rollback(0); rollback(1); rollback(2); acquisition_failure(); abi_transfer(false); abi_transfer(true); mixed();
    }
    assert(built==1800 && dropped==2000);
    assert(!idiom_heap); idiom_cleanup(); puts("PASS: 2000 paths, 1800 boxed and 200 scalar disposals"); return 0;
}
