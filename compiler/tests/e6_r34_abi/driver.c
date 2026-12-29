#ifdef R34_SHARED
#include "idiom_shared_runtime.h"
#else
#include "idiom_stage0_runtime.h"
static int fail_allocation;
static void *alloc_probe(size_t n,size_t s) { if(fail_allocation)return NULL;return calloc(n,s); }
#define IDIOM_RABI_ALLOC(n,s) alloc_probe((n),(s))
#include "idiom_resource_abi_impl.h"
#endif
#include "callee.h"
#include <assert.h>
#include <fcntl.h>
#include <unistd.h>
#define OK(x) assert((x)==IDIOM_RABI_OK)
#define BAD(x) assert((x)==IDIOM_RABI_INVALID)
#define BUSY(x) assert((x)==IDIOM_RABI_BUSY)
static int disposed[4096], nd;
struct payload {int id,fd;};
static void dispose(void *raw) {struct payload *p=raw;assert(close(p->fd)==0);disposed[nd++]=p->id;free(p);}
static idiom_rabi_frame frame(void) {idiom_rabi_frame f;const idiom_rabi_type types[]={FILE_TYPE,FILE_TYPE,FILE_TYPE,OTHER_TYPE,FILE_TYPE};OK(idiom_rabi_open(types,5,&f));return f;}
static idiom_rabi_owner take(idiom_rabi_frame f,size_t i,int id) {struct payload *p=malloc(sizeof *p);assert(p);p->id=id;p->fd=open("/dev/null",O_RDONLY);assert(p->fd>=0);idiom_rabi_owner a;OK(idiom_rabi_adopt(f,i,FILE_TYPE,p,dispose,&a));return a;}
static void still(idiom_rabi_owner a) {idiom_rabi_owner tmp;OK(idiom_rabi_get(a.frame,a.slot,FILE_TYPE,&tmp));assert(tmp.ticket==a.ticket && tmp.generation==a.generation);}
static void preflight(void) {
    idiom_rabi_frame f=frame();idiom_rabi_owner a=take(f,0,1),b=take(f,1,2),other=take(f,2,3),out={0};
    const idiom_rabi_type types[]={FILE_TYPE,FILE_TYPE};const idiom_rabi_arg args[]={{a,FILE_TYPE},{b,FILE_TYPE}};
    idiom_rabi_frame sentinel=UINT64_C(99);
    BUSY(pair_result(f,a,b,2,0,&out));BAD(pair_result(f,a,b,3,0,&out));BAD(pair_result(f,a,a,4,0,&out));
    BAD(idiom_rabi_enter_result(f,args,2,types,2,4,0,&sentinel));assert(sentinel==99);
    idiom_rabi_loan loan;OK(idiom_rabi_borrow_exclusive(b,FILE_TYPE,&loan));BUSY(pair_result(f,a,b,4,0,&out));OK(idiom_rabi_end_loan(loan,FILE_TYPE));
#ifndef R34_SHARED
    fail_allocation=1;assert(pair_result(f,a,b,4,0,&out)==IDIOM_RABI_NOMEM);fail_allocation=0;
#endif
    still(a);still(b);still(other);assert(!out.ticket && nd==0);
    OK(pair_result(f,a,b,0,2,&out));assert(out.ticket==a.ticket && out.generation!=a.generation);assert(nd==1 && disposed[0]==2);
    BAD(idiom_rabi_release(a,FILE_TYPE));BAD(idiom_rabi_release(b,FILE_TYPE));still(other);
    OK(idiom_rabi_finish(f));assert(nd==3 && disposed[1]==1 && disposed[2]==3);
}
static void exception_after_commit(void) {
    idiom_rabi_frame f=frame();idiom_rabi_owner a=take(f,0,4),b=take(f,1,5),other=take(f,2,6),out={0};
    idiom_issue_push();if(setjmp(*idiom_issue_env())==0){(void)pair_result(f,a,b,4,1,&out);abort();}
    assert(strcmp(idiom_issue_take("CallFailure"),"after commit")==0);assert(nd==5 && disposed[3]==5 && disposed[4]==4);
    BAD(idiom_rabi_get(f,0,FILE_TYPE,&out));BAD(idiom_rabi_get(f,1,FILE_TYPE,&out));BAD(idiom_rabi_get(f,4,FILE_TYPE,&out));still(other);
    OK(idiom_rabi_finish(f));assert(nd==6 && disposed[5]==6);
}
static void stress(void) {
    for(int i=0;i<1000;++i){idiom_rabi_frame f=frame();idiom_rabi_owner a=take(f,0,10+2*i),b=take(f,1,11+2*i),out;OK(pair_result(f,a,b,4,0,&out));assert(out.ticket==a.ticket);OK(idiom_rabi_finish(f));assert(disposed[nd-2]==11+2*i && disposed[nd-1]==10+2*i);}
    assert(nd==2006);
}
int main(void) {assert(IDIOM_RABI_VERSION>=3u);preflight();exception_after_commit();stress();idiom_cleanup();puts("PASS: preflight; pinned result slot; precommit rollback; exceptional cleanup; 1000 pairs");return 0;}
