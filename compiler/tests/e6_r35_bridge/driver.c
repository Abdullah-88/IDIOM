#ifdef R35_SHARED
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
#define OK(x) assert((x)==IDIOM_RABI_OK)
#define BAD(x) assert((x)==IDIOM_RABI_INVALID)
#define SITE UINT64_C(21)
#define ORIGIN INT64_C(31)
idiom_rabi_status consume_file(uint64_t,uint64_t,int,int64_t *);
static void plan(int missing) {
    const uint64_t sites[]={SITE};
    /* Separate precommit live and postcommit consumed rows. Include an
     * acquisition-failure row so the test itself obeys the exit schedule. */
    const unsigned char rows[]={2,4,1,4};
    const int64_t origins[]={1,2,10,ORIGIN};
    const unsigned char modes[]={0,0,1,1};
    const char *issues[]={"","","FileResourceFailure","FileResourceFailure"};
    idiom_issue_resource_plan(sites,1);
    idiom_issue_resource_exit_plan(rows,origins,modes,missing?3:4);
    idiom_issue_resource_exact_exception(issues,missing?3:4);
}
static idiom_file_token acquire(void *mark) {
    idiom_issue_note_origin(mark,10);
    idiom_file_token f=idiom_file_open_planned("/dev/zero",SITE);
    idiom_issue_note_origin(mark,ORIGIN);
    return f;
}
static void preflight(void) {
    void *mark=idiom_issue_mark();idiom_issue_push();
    if(setjmp(*idiom_issue_env())!=0)abort();
    plan(0);idiom_file_token f=acquire(mark);
    idiom_rabi_owner out={99,3,77,6};
    BAD(idiom_rabi_enter_planned_file(f.ticket,SITE+1,&out));
    BAD(idiom_rabi_enter_planned_file(f.ticket+1,SITE,&out));
    idiom_issue_note_origin(mark,ORIGIN+1);
    BAD(idiom_rabi_enter_planned_file(f.ticket,SITE,&out));
    idiom_issue_note_origin(mark,ORIGIN);
#ifndef R35_SHARED
    for(int i=1;i<=2;++i){fail_at=i;allocations=0;assert(idiom_rabi_enter_planned_file(f.ticket,SITE,&out)==IDIOM_RABI_NOMEM);fail_at=0;assert(idiom_file_read_byte_scoped(f)==0);}
#endif
    assert(out.frame==99 && out.slot==3 && out.ticket==77 && out.generation==6);
    assert(idiom_file_read_byte_scoped(f)==0);
    OK(idiom_rabi_enter_planned_file(f.ticket,SITE,&out));assert(out.ticket!=f.ticket);
    int64_t byte=99;OK(idiom_rabi_file_read_byte(out,&byte));assert(byte==0);
    idiom_rabi_loan loan;OK(idiom_rabi_borrow_exclusive(out,IDIOM_RABI_FILE_TYPE,&loan));
    assert(idiom_rabi_file_read_byte(out,&byte)==IDIOM_RABI_BUSY);OK(idiom_rabi_end_loan(loan,IDIOM_RABI_FILE_TYPE));
    OK(idiom_rabi_finish(out.frame));BAD(idiom_rabi_file_read_byte(out,&byte));
    BAD(idiom_rabi_enter_planned_file(f.ticket,SITE,&out));
    idiom_issue_pop();
}
static void absent_row(void) {
    void *mark=idiom_issue_mark();idiom_issue_push();if(setjmp(*idiom_issue_env())!=0)abort();
    plan(1);idiom_file_token f=acquire(mark);idiom_rabi_owner out={0};
    BAD(idiom_rabi_enter_planned_file(f.ticket,SITE,&out));assert(!out.ticket);assert(idiom_file_read_byte_scoped(f)==0);idiom_issue_pop();
}
static void normal(void) {
    void *mark=idiom_issue_mark();idiom_issue_push();if(setjmp(*idiom_issue_env())!=0)abort();
    plan(0);idiom_file_token f=acquire(mark);int64_t byte=-1;OK(consume_file(f.ticket,SITE,0,&byte));assert(byte==0);idiom_issue_pop();
}
static void exceptional(void) {
    void *mark=idiom_issue_mark();idiom_issue_push();
    if(setjmp(*idiom_issue_env())==0){plan(0);idiom_file_token f=acquire(mark);int64_t byte=-1;(void)consume_file(f.ticket,SITE,1,&byte);abort();}
    assert(!strcmp(idiom_issue_take("FileResourceFailure"),"after commit"));
}
int main(void) {
    assert(IDIOM_RABI_VERSION==4u);idiom_rabi_owner out={0};BAD(idiom_rabi_enter_planned_file(1,SITE,&out));
    preflight();absent_row();for(int i=0;i<500;++i){normal();exceptional();}
    idiom_cleanup();puts("PASS: lexical-to-ABI file transfer; exact postcommit schedule; stale owner; 500 normal + 500 exceptional calls");return 0;
}
