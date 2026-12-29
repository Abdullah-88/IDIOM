#ifdef R39_SHARED
#include "idiom_shared_runtime.h"
#else
#include "idiom_stage0_runtime.h"
static int fail_at, allocations;
static void *probe(size_t n,size_t s) { if(fail_at && ++allocations==fail_at)return NULL;return calloc(n,s); }
#define IDIOM_RABI_ALLOC(n,s) probe((n),(s))
#include "idiom_resource_abi_impl.h"
#endif
#include <assert.h>
#include <fcntl.h>
#include <unistd.h>
#define SITE UINT64_C(21)
#define PRE INT64_C(31)
#define POST INT64_C(32)
#define OK(x) assert((x)==IDIOM_RABI_OK)
#define BAD(x) assert((x)==IDIOM_RABI_INVALID)
/* Hand-authored exact schedules, not compiler output. Modes: normal 0,
 * checked exceptional 1; states: absent 1, live 2, consumed 4. */
static void plan(int mutation) {
    const uint64_t sites[]={SITE};
    unsigned char rows[]={2,4,1,2,4};
    int64_t origins[]={1,2,10,PRE,POST};
    unsigned char modes[]={0,0,1,1,1};
    const char *issues[]={"","","FileResourceFailure","FileResourceFailure","FileResourceFailure"};
    if(mutation==1) rows[3]=4;
    if(mutation==2) rows[4]=2;
    if(mutation==3) origins[3]=PRE+10;
    if(mutation==4) issues[3]="OtherFailure";
    if(mutation==5) rows[1]=2;
    if(mutation==6) origins[4]=POST+10;
    if(mutation==7) issues[4]="OtherFailure";
    idiom_issue_resource_plan(sites,1);
    idiom_issue_resource_exit_plan(rows,origins,modes,5);
    idiom_issue_resource_exact_exception(issues,5);
}
static idiom_file_token acquire(void *mark) {
    idiom_issue_note_origin(mark,10);
    idiom_file_token f=idiom_file_open_planned("/dev/zero",SITE);
    idiom_issue_note_origin(mark,PRE);
    return f;
}
static void mutation_case(int mutation) {
    void *mark=idiom_issue_mark();idiom_issue_push();if(setjmp(*idiom_issue_env())!=0)abort();
    plan(mutation);idiom_file_token f=acquire(mark);idiom_rabi_owner out={99,3,77,6};
    BAD(idiom_rabi_enter_planned_file_staged(f.ticket,SITE,PRE,POST,&out));
    assert(out.frame==99 && out.slot==3 && out.ticket==77 && out.generation==6);
    assert(idiom_file_read_byte_scoped(f)==0);idiom_issue_pop();
}
static void normal(void) {
    void *mark=idiom_issue_mark();idiom_issue_push();if(setjmp(*idiom_issue_env())!=0)abort();
    plan(0);idiom_file_token f=acquire(mark);idiom_rabi_owner out={0};
    BAD(idiom_rabi_enter_planned_file_staged(f.ticket,SITE,PRE,PRE,&out));
    BAD(idiom_rabi_enter_planned_file_staged(f.ticket,SITE,PRE+1,POST,&out));
    BAD(idiom_rabi_enter_planned_file_staged(f.ticket,SITE+1,PRE,POST,&out));
    BAD(idiom_rabi_enter_planned_file_staged(f.ticket+1,SITE,PRE,POST,&out));
    assert(!out.ticket && idiom_file_read_byte_scoped(f)==0);
    OK(idiom_rabi_enter_planned_file_staged(f.ticket,SITE,PRE,POST,&out));
    assert(out.ticket!=f.ticket);int64_t byte=-1;OK(idiom_rabi_file_read_byte(out,&byte));assert(byte==0);
    OK(idiom_rabi_finish(out.frame));BAD(idiom_rabi_file_read_byte(out,&byte));
    /* The lexical tombstone must not close a newly reused descriptor. */
    int sentinel=open("/dev/null",O_RDONLY);assert(sentinel>=0);
    idiom_issue_pop();assert(fcntl(sentinel,F_GETFD)>=0);assert(close(sentinel)==0);
}
static void before_commit(int injection) {
    void *mark=idiom_issue_mark();idiom_issue_push();
    if(setjmp(*idiom_issue_env())==0){
        plan(0);idiom_file_token f=acquire(mark);
        /* A later ordinary argument can fail before the bridge is called. */
        if(!injection)idiom_rabi_raise("FileResourceFailure","argument failed");
#ifndef R39_SHARED
        idiom_rabi_owner out={99,3,77,6};fail_at=injection;allocations=0;
        assert(idiom_rabi_enter_planned_file_staged(f.ticket,SITE,PRE,POST,&out)==IDIOM_RABI_NOMEM);fail_at=0;
        assert(out.frame==99 && out.slot==3 && out.ticket==77 && out.generation==6);
        assert(idiom_file_read_byte_scoped(f)==0);
        idiom_rabi_raise("FileResourceFailure","allocation failed");
#else
        (void)f;
#endif
        abort();
    }
    assert(!strcmp(idiom_issue_take("FileResourceFailure"),injection?"allocation failed":"argument failed"));
}
static void after_commit(void) {
    void *mark=idiom_issue_mark();idiom_issue_push();
    if(setjmp(*idiom_issue_env())==0){
        plan(0);idiom_file_token f=acquire(mark);idiom_rabi_owner out={0};
        OK(idiom_rabi_enter_planned_file_staged(f.ticket,SITE,PRE,POST,&out));
        /* No manual origin update: the bridge selects postcommit. */
        idiom_rabi_raise("FileResourceFailure","callee failed");abort();
    }
    assert(!strcmp(idiom_issue_take("FileResourceFailure"),"callee failed"));
}
int main(void) {
    for(int i=1;i<=7;++i)mutation_case(i);
    for(int i=0;i<300;++i){normal();before_commit(0);after_commit();
#ifndef R39_SHARED
        before_commit(1);before_commit(2);
#endif
    }
    idiom_cleanup();puts("PASS: exact staged pre/postcommit, seven mutated schedules, cleanup and rollback");return 0;
}
