/* Fault injection into exactly the allocation before ABI call commitment. */
static int deny_frame;
#define IDIOM_RABI_ALLOC(n,s) (deny_frame ? NULL : calloc((n),(s)))
#include "idiom_resource_abi_impl.h"
#include <assert.h>
static int order[2], count, witness=1, payload=2;
static void record(void *p){
    assert(count<2);
    order[count++]=*(int *)p;
}
static void trial(int depth,int fail_at){
    const idiom_rabi_type types[]={93,93,93};
    idiom_rabi_frame frame=0;
    idiom_rabi_owner a,b;
    assert(!idiom_rabi_open(types,3,&frame));
    assert(!idiom_rabi_adopt(frame,0,93,&witness,record,&a));
    assert(!idiom_rabi_adopt(frame,1,93,&payload,record,&b));
    for(int i=0;i<depth;i++){
        idiom_rabi_arg args[]={{a,93},{b,93}};
        idiom_rabi_frame next=0;
        deny_frame=i==fail_at;
        int rc=idiom_rabi_enter_modes(1,frame,args,2,types,3,2,93,&next);
        deny_frame=0;
        if(i==fail_at){
            assert(rc==IDIOM_RABI_NOMEM&&!next&&!count);
            idiom_rabi_owner same;
            assert(!idiom_rabi_get(frame,0,93,&same)&&same.ticket==a.ticket);
            assert(!idiom_rabi_get(frame,1,93,&same)&&same.ticket==b.ticket);
            assert(idiom_rabi_get(frame,2,93,&same));
            /* Retry the identical call using the original tickets. */
            rc=idiom_rabi_enter_modes(1,frame,args,2,types,3,2,93,&next);
        }
        assert(!rc&&next&&!count);
        frame=next;
        assert(!idiom_rabi_get(frame,0,93,&a));
        assert(!idiom_rabi_get(frame,1,93,&b));
        assert(idiom_rabi_release(a,93)!=IDIOM_RABI_OK);
    }
    idiom_rabi_raise("FileResourceFailure","postcommit");
    abort();
}
static void checked(int depth,int fail_at){
    count=0;
    idiom_issue_push();
    if(!setjmp(*idiom_issue_env()))trial(depth,fail_at);
    assert(!strcmp(idiom_issue_take("FileResourceFailure"),"postcommit"));
    assert(count==2&&order[0]==2&&order[1]==1);
    assert(!idiom_context_current()->resources);
}
int main(void){
    for(int depth=1;depth<=16;depth++)for(int fail=-1;fail<depth;fail++)checked(depth,fail);
    idiom_cleanup();
    puts("PASS 152 nested ownership unwind paths with 136 allocation failures and retries");
}
