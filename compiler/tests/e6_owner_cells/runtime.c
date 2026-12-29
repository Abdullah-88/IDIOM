#define _POSIX_C_SOURCE 200809L
#include <stdlib.h>
static int fail_stage;
static void *replace_alloc(size_t n, size_t s) { if (fail_stage) return NULL; return calloc(n,s); }
#define IDIOM_CUSTOM_REPLACE_ALLOC(n,s) replace_alloc((n),(s))
#include "idiom_stage0_runtime.h"
#include <assert.h>
struct payload { int64_t value; char *text; };
static unsigned creates, drops;
static int64_t disposed[32];
static void trace(const void *ptr) { idiom_gc_mark_ptr(((const struct payload *)ptr)->text); }
static void *make_box(int64_t x) {
    if (x < 0) return NULL;
    struct payload *p=malloc(sizeof *p); assert(p);
    p->value=x; p->text=idiom_alloc(8); memcpy(p->text,"managed",8); ++creates; return p;
}
static void drop_box(void *ptr) { struct payload *p=ptr; assert(!strcmp(p->text,"managed")); disposed[drops++]=p->value; }
static int64_t make_scalar(int64_t x) { ++creates; return x; }
static void drop_scalar(int64_t x) { disposed[drops++]=x; }
static void plan(bool box) {
    idiom_issue_push();
    idiom_issue_resource_plan((const uint64_t[]){idiom_custom_plan_key(11)},1);
    if (box) idiom_issue_custom_box_plan(11,make_box,drop_box,trace);
    else idiom_issue_custom_plan(11,make_scalar,drop_scalar);
    idiom_issue_custom_owner_plan(101,11);
    idiom_issue_custom_replacement_plan(101,21);
    idiom_issue_custom_replacement_plan(101,22);
    idiom_issue_custom_replacement_plan(101,23);
    idiom_issue_resource_exit_plan((const unsigned char[]){2,4,1,2,4},(const int64_t[]){0,0,11,23,23},(const unsigned char[]){0,0,1,1,1},5);
    idiom_issue_resource_exact_exception((const char *const[]){"","","FileResourceFailure","FileResourceFailure","FileResourceFailure"},5);
}
static struct idiom_custom_resource *find(idiom_custom_owner h) {
    struct idiom_issue_frame *f; size_t i; return idiom_custom_owner_find(h,101,&f,&i);
}
static void value(idiom_custom_owner h,bool box,int64_t expected) {
    idiom_gc_collect();
    if(box) { const struct payload *p=idiom_custom_owner_box_payload(h,101,trace); assert(p->value==expected && !strcmp(p->text,"managed")); }
    else assert(idiom_custom_owner_payload(h,101)==expected);
}
static void reject_replace(idiom_custom_owner h, bool allocation, bool live, uint64_t ticket, uint64_t site) {
    idiom_issue_push();
    if (setjmp(*idiom_issue_env()) == 0) {
        fail_stage=allocation;
        idiom_issue_note_origin(NULL,23);
        idiom_custom_owner_replace_planned(h,101,23,-1);
        abort();
    }
    (void)idiom_issue_take("FileResourceFailure"); fail_stage=0;
    struct idiom_custom_resource *v=find(h);
    assert(v->live==live && v->ticket==ticket && v->owner_acquisition==site);
}
static void scenario(bool box) {
    creates=drops=0; plan(box);
    idiom_custom_owner h=idiom_custom_owner_open_planned(1,101,11);
    struct idiom_custom_resource *cell=find(h); uint64_t t0=cell->ticket;
    value(h,box,1);
    reject_replace(h,true,true,t0,11);
    if(box) reject_replace(h,false,true,t0,11);
    assert(drops==0 && creates==1); value(h,box,1);
    idiom_custom_owner_replace_planned(h,101,21,2);
    assert(find(h)==cell && cell->ticket!=t0 && cell->owner_acquisition==21 && disposed[0]==1);
    value(h,box,2);
    /* Replace in a protected block, then recover. The stable handle never
       changes, so C99 longjmp cannot make it indeterminate. */
    uint64_t t1=cell->ticket;
    idiom_issue_push();
    if (setjmp(*idiom_issue_env()) == 0) {
        idiom_custom_owner_replace_planned(h,101,22,3);
        idiom_issue_raise("Fault","postcommit"); abort();
    }
    (void)idiom_issue_take("Fault");
    assert(find(h)==cell && cell->ticket!=t1 && cell->owner_acquisition==22 && disposed[1]==2);
    value(h,box,3);
    idiom_custom_owner_close(h,101); assert(drops==3 && disposed[2]==3 && !cell->live);
    reject_replace(h,true,false,cell->ticket,22);
    if(box) reject_replace(h,false,false,cell->ticket,22);
    idiom_custom_owner_replace_planned(h,101,23,4); value(h,box,4);
    assert(find(h)==cell && cell->owner_acquisition==23 && drops==3);
    idiom_issue_pop(); assert(creates==4 && drops==4 && disposed[3]==4);
    idiom_gc_collect();
}
static void exceptional_exit(bool closed) {
    creates=drops=0; plan(true);
    if (setjmp(*idiom_issue_env())==0) {
        idiom_custom_owner h=idiom_custom_owner_open_planned(9,101,11);
        if(closed) idiom_custom_owner_close(h,101);
        idiom_issue_note_origin(NULL,23);
        idiom_custom_owner_replace_planned(h,101,23,-1); abort();
    }
    (void)idiom_issue_take("FileResourceFailure"); assert(creates==1 && drops==1 && disposed[0]==9);
}
int main(int argc,char **argv) {
    if(argc>1) {
        plan(true); idiom_custom_owner h=idiom_custom_owner_open_planned(1,101,11);
        if(!strcmp(argv[1],"site")) idiom_custom_owner_replace_planned(h,101,99,2);
        if(!strcmp(argv[1],"binding")) idiom_custom_owner_replace_planned(h,102,21,2);
        if(!strcmp(argv[1],"corrupt-site")) { find(h)->owner_acquisition=99; idiom_issue_pop(); }
        if(!strcmp(argv[1],"corrupt-binding")) { find(h)->owner_binding=99; idiom_issue_pop(); }
        if(!strcmp(argv[1],"stale")) { idiom_issue_pop(); plan(true); (void)idiom_custom_owner_open_planned(1,101,11); (void)idiom_custom_owner_payload(h,101); }
        if(!strcmp(argv[1],"raw")) { (void)idiom_custom_resource_lookup((idiom_custom_token){find(h)->ticket}); }
        abort();
    }
    for(unsigned i=0;i<100;i++) { scenario(false); scenario(true); exceptional_exit(false); exceptional_exit(true); }
    idiom_cleanup(); puts("owner cell scenarios passed: 400"); return 0;
}
