/* Independent C consumer of both runtime APIs. This is not native IDIOM
 * token conversion: custom plan tokens and ABI owners remain distinct. */
#include "idiom_shared_runtime.h"
#include <assert.h>
#include <string.h>
static unsigned count;
static int64_t events[4];
static int64_t build(int64_t n) { return n+1; }
static void custom_drop(int64_t n) { assert(count<4); events[count++]=n; }
static void abi_drop(void *p) { assert(count<4); events[count++]=*(int64_t *)p; free(p); }
static void setup(unsigned mode, unsigned char custom_state) {
    idiom_issue_resource_plan((const uint64_t[]){idiom_custom_plan_key(1)},1);
    idiom_issue_custom_plan(1,build,custom_drop);
    idiom_issue_resource_exit_plan(&custom_state,(const int64_t[]){9},(const unsigned char[]){(unsigned char)mode},1);
    idiom_issue_resource_exact_exception((const char *const[]){mode==1?"TestFault":""},1);
}
static void acquire(bool closed) {
    idiom_custom_token t=idiom_custom_acquire_planned(10,1);
    assert(idiom_custom_payload_scoped(t)==11);
    if(closed) (void)idiom_custom_close_result_scoped(t);
    const idiom_rabi_type types[]={1,1}; idiom_rabi_frame f,child;
    idiom_rabi_owner a,b; int64_t *x=malloc(sizeof *x),*y=malloc(sizeof *y); assert(x&&y); *x=21;*y=31;
    assert(idiom_rabi_open(types,2,&f)==IDIOM_RABI_OK);
    assert(idiom_rabi_adopt(f,0,1,x,abi_drop,&a)==IDIOM_RABI_OK);
    assert(idiom_rabi_adopt(f,1,1,y,abi_drop,&b)==IDIOM_RABI_OK);
    const idiom_rabi_arg args[]={{a,1},{b,1}};
    assert(idiom_rabi_enter(f,args,2,types,2,&child)==IDIOM_RABI_OK);
    /* Leave both frames live for the exact same issue-stack unwind. */
}
static void check(bool closed,bool exceptional) {
    void *mark=idiom_issue_mark();
    count=0;idiom_issue_push();
    setup(exceptional?1:0,closed?4:2);
    if(setjmp(*idiom_issue_env())==0) {
        acquire(closed);
        if(exceptional) { idiom_issue_note_origin(mark,9); idiom_rabi_raise("TestFault","mixed unwind"); }
        idiom_issue_pop();
    } else {
        assert(exceptional);assert(!strcmp(idiom_issue_take("TestFault"),"mixed unwind"));
    }
    assert(count==3);
    if(closed) assert(events[0]==11&&events[1]==31&&events[2]==21);
    else assert(events[0]==31&&events[1]==21&&events[2]==11);
}
int main(void) {
    for(int i=0;i<100;++i) {check(false,false);check(true,false);check(false,true);check(true,true);}
    idiom_cleanup();puts("PASS planned custom resource + ABI frames: 400 normal/exceptional/tombstone paths");return 0;
}
