#include "idiom_stage0_runtime.h"
#include <assert.h>
static char path[] = "/tmp/idiom-resource-XXXXXX";
static int unwind_fd, outer_fd, inner_fd, thread_fd, closed_fd;
static idiom_file_token expired, foreign, f, moved_from;
static void closed(int fd) { errno=0; assert(fcntl(fd,F_GETFD)==-1 && errno==EBADF); }
static void pass(const char *s) { puts(s); }
static void *foreign_worker(void *unused) {
    (void)unused;
    idiom_issue_push();
    if (!setjmp(*idiom_issue_env())) { (void)idiom_file_read_byte_scoped(foreign); abort(); }
    else assert(!strcmp(idiom_issue_take("FileResourceFailure"),"invalid, foreign or closed file token"));
    idiom_file_token t=idiom_file_open_read_scoped(path);
    thread_fd=idiom_file_resource_lookup(t)->fd;
    return NULL; /* TLS teardown closes the descriptor. */
}
int main(void) {
    int tmp=mkstemp(path); assert(tmp>=0);
    const unsigned char bytes[]={0,127,255}; assert(write(tmp,bytes,sizeof bytes)==(ssize_t)sizeof bytes); assert(!close(tmp));
    struct idiom_resource *base=idiom_resource_scope_mark();
    f=idiom_file_open_read_scoped(path); int fd=idiom_file_resource_lookup(f)->fd;
    assert(fcntl(fd,F_GETFD)&FD_CLOEXEC); assert(idiom_file_read_byte_scoped(f)==0); assert(idiom_file_read_byte_scoped(f)==127); assert(idiom_file_read_byte_scoped(f)==255); assert(idiom_file_read_byte_scoped(f)==-1); pass("binary bytes and EOF; close-on-exec");
    moved_from=f; f=idiom_file_move_scoped(f); assert(f.ticket!=moved_from.ticket); assert(idiom_file_resource_lookup(f)->fd==fd);
    idiom_issue_push(); if (!setjmp(*idiom_issue_env())) { (void)idiom_file_move_scoped(moved_from); abort(); }
    else { assert(!strcmp(idiom_issue_take("FileResourceFailure"),"invalid, foreign or closed file token")); }
    pass("move invalidates old token without closing descriptor");
    fd=idiom_file_resource_lookup(f)->fd; closed_fd=fd; idiom_file_close_scoped(f); closed(fd); expired=f; pass("explicit close");
    idiom_issue_push(); if (!setjmp(*idiom_issue_env())) { idiom_file_close_scoped(expired); abort(); }
    else { assert(!strcmp(idiom_issue_take("FileResourceFailure"),"invalid, foreign or closed file token")); } pass("double close rejected");
    /* Force descriptor number reuse while the closed resource tombstone remains. */
    int reused=open(path,O_RDONLY|O_CLOEXEC); assert(reused==closed_fd);
    idiom_resource_scope_restore(base); assert(fcntl(reused,F_GETFD)>=0); assert(!close(reused));
    pass("closed tombstone does not close a reused descriptor");
    idiom_issue_push(); if (!setjmp(*idiom_issue_env())) { idiom_file_token t=idiom_file_open_read_scoped(path); unwind_fd=idiom_file_resource_lookup(t)->fd; idiom_issue_raise("Fault","unwind"); abort(); }
    else { closed(unwind_fd); assert(!strcmp(idiom_issue_take("Fault"),"unwind")); } pass("exception cleanup before handler");
    idiom_issue_push(); f=idiom_file_open_read_scoped(path); fd=idiom_file_resource_lookup(f)->fd; idiom_issue_pop(); closed(fd); pass("normal handler cleanup");
    f=idiom_file_open_read_scoped(path); outer_fd=idiom_file_resource_lookup(f)->fd;
    idiom_issue_push(); if (!setjmp(*idiom_issue_env())) { idiom_file_token t=idiom_file_open_read_scoped(path); inner_fd=idiom_file_resource_lookup(t)->fd; idiom_issue_raise("Fault","nested"); abort(); }
    else { closed(inner_fd); assert(fcntl(outer_fd,F_GETFD)>=0); assert(!strcmp(idiom_issue_take("Fault"),"nested")); } pass("nested handler preserves outer resource");
    for (int i=0;i<200;++i) { struct idiom_resource *loop=idiom_resource_scope_mark(); idiom_file_token t=idiom_file_open_read_scoped(path); fd=idiom_file_resource_lookup(t)->fd; idiom_resource_scope_restore(loop); closed(fd); if(i==199)break; }
    pass("200 loop-scope restores");
    foreign=f; pthread_t worker; assert(!pthread_create(&worker,NULL,foreign_worker,NULL)); assert(!pthread_join(worker,NULL)); closed(thread_fd); assert(idiom_file_read_byte_scoped(f)==0); pass("foreign token rejected and TLS destructor closes");
    idiom_issue_push(); if (!setjmp(*idiom_issue_env())) { (void)idiom_file_open_read_scoped("/nonexistent/idiom-test-file"); abort(); }
    else { assert(!strcmp(idiom_issue_take("FileResourceFailure"),"cannot open file")); } assert(fcntl(outer_fd,F_GETFD)>=0); pass("acquisition failure leaves outer resource live");
    idiom_issue_push(); if (!setjmp(*idiom_issue_env())) {
        idiom_file_token dir=idiom_file_open_read_scoped("/"); unwind_fd=idiom_file_resource_lookup(dir)->fd;
        (void)idiom_file_read_byte_scoped(dir); abort();
    } else { closed(unwind_fd); assert(!strcmp(idiom_issue_take("FileResourceFailure"),"cannot read byte")); }
    pass("read failure closes acquired resource");
    idiom_resource_scope_restore(base); closed(outer_fd); assert(idiom_resource_scope_mark()==base); pass("lexical cleanup restores mark");
    assert(!unlink(path)); idiom_cleanup(); return 0;
}
