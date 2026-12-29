#include "idiom_stage0_runtime.h"
#include <assert.h>
static int fd;
static bool observed;
static uint64_t active_site;
static void observe(void *ignored) {
    (void)ignored;
    assert(fcntl(fd,F_GETFD)>=0);
    /* Buffer must have been popped before this observer is called. */
    for(struct idiom_resource *r=idiom_context_current()->resources;r;r=r->next)
        assert(r->planned_site != active_site);
    observed=true;
}
static void valid(void) {
    const uint64_t plan[]={idiom_buffer_plan_key(30),idiom_buffer_plan_key(20),10};
    for(int i=0;i<200;i++) {
        idiom_issue_push(); idiom_issue_resource_plan(plan,3);
        idiom_file_token f=idiom_file_open_planned("/dev/zero",10);
        fd=idiom_file_resource_lookup(f)->fd;
        struct idiom_resource *r=calloc(1,sizeof *r);assert(r);
        r->dispose=observe;r->next=idiom_context_current()->resources;
        idiom_context_current()->resources=r;
        idiom_buffer_token b=idiom_buffer_allocate_planned(64,20);
        active_site=idiom_buffer_plan_key(20); idiom_buffer_resource_lookup(b)->data[0]=42;
        b=idiom_buffer_move_scoped(b);
        assert(idiom_buffer_read_byte_scoped(b)==42);
        idiom_buffer_token z=idiom_buffer_allocate_planned(0,30);
        assert(idiom_buffer_read_byte_scoped(z)==-1);
        assert(idiom_buffer_close_result_scoped(z)==0);
        observed=false; idiom_issue_pop(); assert(observed);
        errno=0;assert(fcntl(fd,F_GETFD)==-1 && errno==EBADF);
    }
    idiom_issue_push(); idiom_issue_resource_plan(plan,3);
    if (!setjmp(*idiom_issue_env())) {
        idiom_file_token f=idiom_file_open_planned("/dev/zero",10);fd=idiom_file_resource_lookup(f)->fd;
        (void)idiom_buffer_allocate_planned(64,20);
        (void)idiom_buffer_allocate_planned(-1,30); abort();
    } else {
        assert(!strcmp(idiom_issue_take("FileResourceFailure"),"buffer size out of range"));
        errno=0;assert(fcntl(fd,F_GETFD)==-1 && errno==EBADF);
        assert(!idiom_context_current()->resources);
    }
    idiom_issue_push(); idiom_issue_resource_plan((const uint64_t[]){idiom_buffer_plan_key(20)},1);
    if (!setjmp(*idiom_issue_env())) {
        idiom_buffer_token b=idiom_buffer_allocate_planned(1,20);
        idiom_buffer_token moved=idiom_buffer_move_scoped(b);
        assert(idiom_buffer_read_byte_scoped(moved)==0);
        (void)idiom_buffer_read_byte_scoped(b); abort();
    } else {
        assert(!strcmp(idiom_issue_take("FileResourceFailure"),"invalid, foreign or closed buffer token"));
    }
    idiom_cleanup(); puts("mixed runtime passed");
}
int main(int argc,char **argv) {
    if(argc==1) {valid(); return 0;}
    idiom_issue_push();
    if(!strcmp(argv[1],"wrong-kind")) {
        idiom_issue_resource_plan((const uint64_t[]){10},1);
        (void)idiom_buffer_allocate_planned(1,10);
    } else if(!strcmp(argv[1],"duplicate-kind")) {
        idiom_issue_resource_plan((const uint64_t[]){10,idiom_buffer_plan_key(10)},2);
    } else if(!strcmp(argv[1],"corrupt-kind")) {
        idiom_issue_resource_plan((const uint64_t[]){idiom_buffer_plan_key(10)},1);
        (void)idiom_buffer_allocate_planned(1,10);
        idiom_context_current()->resources->planned_site=10;
        idiom_issue_pop();
    } else return 2;
    return 3;
}
