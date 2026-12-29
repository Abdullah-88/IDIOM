/* Trusted host ABI witness, not IDIOM source lowering. GNU linker wrapping
 * forces a post-close EIO without leaking a descriptor. */
#ifdef R40_SHARED
#include "idiom_shared_runtime.h"
#else
#include "idiom_stage0_runtime.h"
#include "idiom_resource_abi_impl.h"
#endif
#include <assert.h>
#include <errno.h>
#include <fcntl.h>
#include <unistd.h>
#define OK(x) assert((x)==IDIOM_RABI_OK)
#define BAD(x) assert((x)==IDIOM_RABI_INVALID)
#define SITE UINT64_C(21)
#define PRE INT64_C(31)
#define POST INT64_C(32)
static int inject, failures, counted, watch, watched_fd, duplicate, record_read, read_failures;
int __real_close(int fd);
ssize_t __real_read(int fd,void *buf,size_t count);
ssize_t __wrap_read(int fd,void *buf,size_t count){
    if(record_read){record_read=0;watch=1;watched_fd=fd;}
    return __real_read(fd,buf,count);
}
int __wrap_close(int fd){
    if(watch && fd==watched_fd) ++duplicate;
    int rc=__real_close(fd);
    if(inject){inject=0;++counted;assert(rc==0);watch=1;watched_fd=fd;errno=EIO;return -1;}
    return rc;
}
static idiom_rabi_owner acquire(void *mark,const char *file_path){
    const uint64_t sites[]={SITE};const unsigned char rows[]={2,4,1,2,4};
    const int64_t origins[]={1,2,10,PRE,POST};const unsigned char modes[]={0,0,1,1,1};
    const char *issues[]={"","","FileResourceFailure","FileResourceFailure","FileResourceFailure"};
    idiom_issue_resource_plan(sites,1);idiom_issue_resource_exit_plan(rows,origins,modes,5);idiom_issue_resource_exact_exception(issues,5);
    idiom_issue_note_origin(mark,10);idiom_file_token f=idiom_file_open_planned(file_path,SITE);idiom_issue_note_origin(mark,PRE);
    idiom_rabi_owner owner={0};OK(idiom_rabi_enter_planned_file_staged(f.ticket,SITE,PRE,POST,&owner));return owner;
}
static void normal(void){
    void *mark=idiom_issue_mark();idiom_issue_push();if(setjmp(*idiom_issue_env())!=0)abort();
    idiom_rabi_owner owner=acquire(mark,"/dev/zero");idiom_rabi_owner stale=owner;stale.ticket++;
    BAD(idiom_rabi_file_close(stale));stale=owner;stale.generation++;BAD(idiom_rabi_file_close(stale));
    stale=owner;stale.slot++;BAD(idiom_rabi_file_close(stale));
    idiom_rabi_frame nested=0;OK(idiom_rabi_open(NULL,0,&nested));BAD(idiom_rabi_file_close(owner));OK(idiom_rabi_finish(nested));
    idiom_rabi_loan loan={0};OK(idiom_rabi_borrow_exclusive(owner,IDIOM_RABI_FILE_TYPE,&loan));
    assert(idiom_rabi_file_close(owner)==IDIOM_RABI_BUSY);OK(idiom_rabi_end_loan(loan,IDIOM_RABI_FILE_TYPE));
    int64_t byte=-2;OK(idiom_rabi_file_read_byte(owner,&byte));assert(byte==0);
    OK(idiom_rabi_file_close(owner));BAD(idiom_rabi_file_close(owner));BAD(idiom_rabi_file_read_byte(owner,&byte));
    idiom_rabi_owner out={0};BAD(idiom_rabi_get(owner.frame,owner.slot,IDIOM_RABI_FILE_TYPE,&out));
    int sentinel=open("/dev/null",O_RDONLY);assert(sentinel>=0);OK(idiom_rabi_finish(owner.frame));idiom_issue_pop();assert(fcntl(sentinel,F_GETFD)>=0);assert(close(sentinel)==0);
}
static void failure(void){
    void *mark=idiom_issue_mark();idiom_issue_push();
    if(setjmp(*idiom_issue_env())==0){idiom_rabi_owner owner=acquire(mark,"/dev/zero");inject=1;(void)idiom_rabi_file_close(owner);abort();}
    assert(!inject);assert(!strcmp(idiom_issue_take("FileResourceFailure"),"cannot close file"));
    assert(watch && !duplicate);watch=0;++failures;
    int sentinel=open("/dev/null",O_RDONLY);assert(sentinel>=0);assert(fcntl(sentinel,F_GETFD)>=0);assert(close(sentinel)==0);
}
static void read_failure(void){
    void *mark=idiom_issue_mark();idiom_issue_push();
    if(setjmp(*idiom_issue_env())==0){
        idiom_rabi_owner owner=acquire(mark,"/tmp");int64_t value=-1;record_read=1;
        (void)idiom_rabi_file_read_byte(owner,&value);abort();
    }
    assert(!record_read);assert(!strcmp(idiom_issue_take("FileResourceFailure"),"cannot read byte"));
    assert(watch && duplicate==1);watch=0;duplicate=0;++read_failures;
}
int main(void){for(int i=0;i<300;++i){normal();failure();read_failure();}assert(counted==300 && failures==300 && read_failures==300);idiom_cleanup();puts("PASS: checked close, ownership invalidation, loan/stale rejection, descriptor reuse, 300 forced close and 300 actual read failures");return 0;}
