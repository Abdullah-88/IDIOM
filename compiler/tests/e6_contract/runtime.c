#include "idiom_stage0_runtime.h"
#include <assert.h>
static int a_fd, b_fd;
static void closed(int fd) { errno=0; assert(fcntl(fd,F_GETFD)==-1 && errno==EBADF); }
/* A foreign runtime callback between two file slots observes the disposal
 * order, rather than merely checking both descriptors at final exit. */
static void observe_lifo(void *opaque) {
    (void)opaque;
    closed(b_fd);
    assert(fcntl(a_fd,F_GETFD)>=0);
}
static void valid(void) {
    const uint64_t plan[]={30,20,10};
    idiom_issue_push(); idiom_issue_resource_plan(plan,3);
    idiom_file_token a=idiom_file_open_planned("/dev/zero",10);
    idiom_file_token b=idiom_file_open_planned("/dev/zero",20);
    a_fd=idiom_file_resource_lookup(a)->fd; b_fd=idiom_file_resource_lookup(b)->fd;
    b=idiom_file_move_scoped(b);
    assert(idiom_file_resource_lookup(b)->fd==b_fd);
    idiom_file_close_scoped(a); closed(a_fd);
    int reused=open("/dev/zero",O_RDONLY|O_CLOEXEC); assert(reused==a_fd);
    idiom_issue_pop(); closed(b_fd); assert(fcntl(reused,F_GETFD)>=0); assert(close(reused)==0);
    puts("prefix, move, and closed-slot reuse passed");
    idiom_issue_push(); idiom_issue_resource_plan(plan,3);
    if (!setjmp(*idiom_issue_env())) {
        idiom_file_token t=idiom_file_open_planned("/dev/zero",10); a_fd=idiom_file_resource_lookup(t)->fd;
        (void)idiom_file_open_planned("/dev/null/nonexistent",20); abort();
    } else { closed(a_fd); assert(!strcmp(idiom_issue_take("FileResourceFailure"),"cannot open file")); }
    puts("failed acquisition cleans only acquired prefix");
    idiom_issue_push(); idiom_issue_resource_plan(plan,3);
    a=idiom_file_open_planned("/dev/zero",10); a_fd=idiom_file_resource_lookup(a)->fd;
    idiom_issue_push(); idiom_issue_resource_plan(plan,3);
    b=idiom_file_open_planned("/dev/zero",10); b_fd=idiom_file_resource_lookup(b)->fd;
    idiom_issue_pop(); closed(b_fd); assert(fcntl(a_fd,F_GETFD)>=0);
    idiom_issue_pop(); closed(a_fd);
    puts("same slot IDs isolated by frame");
    idiom_issue_push(); idiom_issue_resource_plan(plan,3);
    a=idiom_file_open_planned("/dev/zero",10); a_fd=idiom_file_resource_lookup(a)->fd;
    struct idiom_resource *observer=calloc(1,sizeof *observer);assert(observer);
    observer->dispose=observe_lifo;observer->next=idiom_context_current()->resources;
    idiom_context_current()->resources=observer;
    b=idiom_file_open_planned("/dev/zero",20); b_fd=idiom_file_resource_lookup(b)->fd;
    idiom_issue_pop(); closed(a_fd);closed(b_fd);
    puts("observed typed disposal order across mixed runtime entries");
    idiom_cleanup();
}
int main(int argc,char **argv) {
    const uint64_t plan[]={20,10};
    if(argc==1) {valid();return 0;}
    if(!strcmp(argv[1],"missing")) {idiom_issue_push();(void)idiom_file_open_planned("/dev/zero",10);}
    else if(!strcmp(argv[1],"duplicate")) {idiom_issue_push();idiom_issue_resource_plan((const uint64_t[]){10,10},2);}
    else if(!strcmp(argv[1],"order")) {idiom_issue_push();idiom_issue_resource_plan(plan,2);(void)idiom_file_open_planned("/dev/zero",20);}
    else if(!strcmp(argv[1],"unplanned")) {idiom_issue_push();idiom_issue_resource_plan(plan,2);(void)idiom_file_open_read_scoped("/dev/zero");idiom_issue_pop();}
    else if(!strcmp(argv[1],"repeat")) {idiom_issue_push();idiom_issue_resource_plan(plan,2);(void)idiom_file_open_planned("/dev/zero",10);(void)idiom_file_open_planned("/dev/zero",10);}
    else if(!strcmp(argv[1],"corrupt")) {idiom_issue_push();idiom_issue_resource_plan(plan,2);(void)idiom_file_open_planned("/dev/zero",10);idiom_context_current()->resources->planned_site=20;idiom_issue_pop();}
    else return 2;
    return 3; /* all invalid cases must fail closed */
}
