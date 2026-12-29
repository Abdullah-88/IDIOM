#include "idiom_stage0_runtime.h"
#include <assert.h>
#include <fcntl.h>
#include <unistd.h>
static int fail_alloc;
static void *test_alloc(size_t n,size_t s) { if(fail_alloc && --fail_alloc==0){return NULL;}return calloc(n,s); }
#define IDIOM_RABI_ALLOC(n,s) test_alloc((n),(s))
#include "idiom_resource_abi_impl.h"
#include "routines.h"
static int disposed[4096], nd;
struct payload { int id, fd; };
static void drop(void *p) { struct payload *v=p; assert(close(v->fd)==0); disposed[nd++]=v->id; free(v); }
#define OK(x) assert((x)==IDIOM_RABI_OK)
#define BAD(x) assert((x)==IDIOM_RABI_INVALID)
static idiom_rabi_frame open_frame(void) { idiom_rabi_frame f; const idiom_rabi_type types[]={FILE_TYPE,FILE_TYPE,FILE_TYPE,OTHER_TYPE}; OK(idiom_rabi_open(types,4,&f)); return f; }
static idiom_rabi_owner acquire(idiom_rabi_frame f,size_t i,int id) { struct payload *p=malloc(sizeof *p);assert(p);p->id=id;p->fd=open("/dev/null",O_RDONLY);assert(p->fd>=0);idiom_rabi_owner h; OK(idiom_rabi_adopt(f,i,FILE_TYPE,p,drop,&h));return h; }
static void expect(int n,int a,int b) { assert(nd==n);assert(disposed[n-2]==a);assert(disposed[n-1]==b); }
static void normal_and_rollback(void) {
    idiom_rabi_frame f=open_frame(); idiom_rabi_owner a=acquire(f,0,1), b=acquire(f,1,2), tmp;
    assert(consume_pair(f,a,a,0)==IDIOM_RABI_INVALID); assert(nd==0);
    fail_alloc=1; assert(consume_pair(f,a,b,0)==IDIOM_RABI_NOMEM); assert(nd==0);
    OK(idiom_rabi_get(f,0,FILE_TYPE,&tmp));assert(tmp.ticket==a.ticket);
    OK(consume_pair(f,a,b,0));expect(2,2,1);
    BAD(idiom_rabi_release(a,FILE_TYPE));BAD(idiom_rabi_get(f,1,FILE_TYPE,&tmp));OK(idiom_rabi_finish(f));assert(nd==2);
}
static void exceptional(void) {
    idiom_rabi_frame f=open_frame();idiom_rabi_owner a=acquire(f,0,3),b=acquire(f,1,4),c=acquire(f,2,5),tmp;
    idiom_issue_push();if(setjmp(*idiom_issue_env())==0){OK(consume_pair(f,a,b,1));abort();}
    assert(strcmp(idiom_issue_take("CallFailure"),"after commit")==0);expect(4,4,3);
    BAD(idiom_rabi_get(f,0,FILE_TYPE,&tmp));OK(idiom_rabi_get(f,2,FILE_TYPE,&tmp));assert(tmp.ticket==c.ticket);
    OK(idiom_rabi_finish(f));assert(nd==5 && disposed[4]==5);
}
static void recursion_and_aba(void) {
    idiom_rabi_frame f=open_frame();idiom_rabi_owner a=acquire(f,0,6),b;
    OK(relay(f,a,0,31,&b));assert(a.ticket==b.ticket && a.generation!=b.generation && nd==5);
    BAD(idiom_rabi_release(a,FILE_TYPE));OK(idiom_rabi_release(b,FILE_TYPE));assert(nd==6 && disposed[5]==6);OK(idiom_rabi_finish(f));
}
static void failed_publication(void) {
    idiom_rabi_frame f=open_frame();idiom_rabi_owner a=acquire(f,0,7),b=acquire(f,1,8),tmp;
    idiom_issue_push();if(setjmp(*idiom_issue_env())==0){OK(relay(f,a,1,0,&tmp));abort();}
    assert(strcmp(idiom_issue_take("CallFailure"),"result publication failed")==0);assert(nd==7 && disposed[6]==7);
    OK(idiom_rabi_get(f,1,FILE_TYPE,&tmp));assert(tmp.ticket==b.ticket);OK(idiom_rabi_finish(f));assert(nd==8 && disposed[7]==8);
}
static void validation_and_reuse(void) {
    idiom_rabi_frame f=open_frame(), child=0;idiom_rabi_owner a=acquire(f,0,9),b=acquire(f,1,10),tmp;
    const idiom_rabi_type types[]={FILE_TYPE,OTHER_TYPE}; const idiom_rabi_arg bad[]={{a,FILE_TYPE},{b,FILE_TYPE}};
    BAD(idiom_rabi_enter(f,bad,2,types,2,&child));assert(child==0);BAD(idiom_rabi_release(a,OTHER_TYPE));
    OK(idiom_rabi_release(a,FILE_TYPE));tmp=acquire(f,0,11);BAD(idiom_rabi_release(a,FILE_TYPE));
    idiom_issue_push();assert(idiom_rabi_finish(f)==IDIOM_RABI_BUSY);idiom_issue_pop();
    OK(idiom_rabi_finish(f));expect(11,11,10);BAD(idiom_rabi_release(tmp,FILE_TYPE));
}
static void argument_failure(void) {
    idiom_rabi_frame f=open_frame();idiom_rabi_owner a=acquire(f,0,12),b=acquire(f,1,13),tmp;
    idiom_issue_push();if(setjmp(*idiom_issue_env())==0){
        /* Argument 1 is staged, not moved; argument 2 raises before invocation. */
        idiom_rabi_arg staged[2]; staged[0]=(idiom_rabi_arg){a,FILE_TYPE};
        idiom_rabi_raise("ArgumentFailure","before commit");
        staged[1]=(idiom_rabi_arg){b,FILE_TYPE};
        assert(staged[0].owner.ticket==a.ticket && staged[1].owner.ticket==b.ticket); abort();
    }
    assert(strcmp(idiom_issue_take("ArgumentFailure"),"before commit")==0);assert(nd==11);
    OK(idiom_rabi_get(f,0,FILE_TYPE,&tmp));assert(tmp.ticket==a.ticket);
    OK(idiom_rabi_get(f,1,FILE_TYPE,&tmp));assert(tmp.ticket==b.ticket);
    OK(idiom_rabi_finish(f));expect(13,13,12);
}
static void *other_context(void *opaque) {
    idiom_rabi_owner owner=*(idiom_rabi_owner *)opaque;
    BAD(idiom_rabi_release(owner,FILE_TYPE));idiom_cleanup();return NULL;
}
static void factory_context(void) {
    idiom_rabi_frame f=open_frame();idiom_rabi_owner a;
    struct payload *p=malloc(sizeof *p);assert(p);p->id=14;p->fd=open("/dev/null",O_RDONLY);assert(p->fd>=0);
    OK(factory(f,0,p,drop,&a));assert(nd==13);
    pthread_t thread;assert(pthread_create(&thread,NULL,other_context,&a)==0);assert(pthread_join(thread,NULL)==0);
    OK(idiom_rabi_release(a,FILE_TYPE));assert(nd==14 && disposed[13]==14);OK(idiom_rabi_finish(f));
}
static void recursive_failure(void) {
    idiom_rabi_frame f=open_frame();idiom_rabi_owner a=acquire(f,0,15),tmp;
    idiom_issue_push();if(setjmp(*idiom_issue_env())==0){
        fail_alloc=3;OK(relay(f,a,1,10,&tmp));abort();
    }
    assert(strcmp(idiom_issue_take("CallFailure"),"recursive call failed")==0);
    assert(nd==15 && disposed[14]==15);BAD(idiom_rabi_get(f,0,FILE_TYPE,&tmp));OK(idiom_rabi_finish(f));
}
static void nested_recovery(void) {
    idiom_rabi_frame f=open_frame(),child;idiom_rabi_owner a=acquire(f,0,16),local,result;
    const idiom_rabi_type types[]={FILE_TYPE};const idiom_rabi_arg args[]={{a,FILE_TYPE}};
    OK(idiom_rabi_enter(f,args,1,types,1,&child));OK(idiom_rabi_get(child,0,FILE_TYPE,&local));
    idiom_issue_push();if(setjmp(*idiom_issue_env())==0){idiom_rabi_raise("LocalFailure","inside callee");abort();}
    assert(strcmp(idiom_issue_take("LocalFailure"),"inside callee")==0);assert(nd==15);
    OK(idiom_rabi_return(local,FILE_TYPE,f,1,&result));assert(result.ticket==a.ticket);
    OK(idiom_rabi_finish(f));assert(nd==16 && disposed[15]==16);
}
static void stress(void) {
    for(int i=0;i<1000;i++){idiom_rabi_frame f=open_frame();idiom_rabi_owner a=acquire(f,0,100+i),b;OK(relay(f,a,1,2,&b));OK(idiom_rabi_finish(f));}
    assert(nd==1016);
}
int main(void) { normal_and_rollback();exceptional();recursion_and_aba();failed_publication();validation_and_reuse();argument_failure();factory_context();recursive_failure();nested_recovery();stress();idiom_cleanup();puts("PASS: independent objects; transactional entry; exceptions; recursion; stale owners; 1000 FD iterations");return 0; }
