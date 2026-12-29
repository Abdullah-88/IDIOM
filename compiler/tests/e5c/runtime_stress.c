/* Run only the repository-owned fixture. No language-level concurrency syntax. */
#define main idiom_fixture_main
#include "worker.c"
#undef main
#include "idiom_native_tasks.h"
#include <assert.h>
#include <sched.h>

static void pass(const char *s) { printf("PASS %s\n", s); }
static int64_t compute_cb(int64_t x, struct idiom_task_control *c) {
    (void)c;
    assert(idiom_argument_count() == 0);
    return idiom_r_compute(x);
}
static int64_t fail_cb(int64_t x, struct idiom_task_control *c) {
    (void)c; idiom_r_fail(x); return -1;
}
static int64_t aggregate_cb(int64_t x, struct idiom_task_control *c) {
    (void)c; idiom_r_failAggregate(x); return -1;
}
static int64_t cancel_cb(int64_t x, struct idiom_task_control *c) {
    while (!idiom_task_cancel_requested(c)) sched_yield();
    return x;
}
static int64_t foreign_process_cb(int64_t x, struct idiom_task_control *c) {
    (void)c; return idiom_process_wait_scoped((uint64_t)x);
}
static idiom_list_str args_sleep(void) {
    const char *data[] = {"/bin/sleep", "30"};
    idiom_list_str a = { (const char **)data, 2, 2 }; /* copied before stack exits */
    return idiom_list_str_copy(a);
}
static void assert_reaped(pid_t pid) {
    int status = 0; errno = 0;
    assert(waitpid(pid, &status, WNOHANG) == -1 && errno == ECHILD);
}
static pid_t unwind_pid;
static void check_resources(void) {
    idiom_issue_push();
    if (setjmp(*idiom_issue_env()) == 0) {
        uint64_t t = idiom_process_start_scoped(args_sleep());
        unwind_pid = idiom_process_lookup(t)->pid;
        idiom_issue_raise("Unwind", "cleanup");
        abort();
    } else {
        assert(!strcmp(idiom_issue_take("Unwind"), "cleanup"));
        assert_reaped(unwind_pid);
    }
    pass("exception cancels and reaps child before recovery");
    idiom_issue_push();
    uint64_t t = idiom_process_start_scoped(args_sleep());
    pid_t pid = idiom_process_lookup(t)->pid;
    idiom_issue_pop(); assert_reaped(pid);
    pass("normal handler pop cancels and reaps child");
    t = idiom_process_start_scoped(args_sleep()); pid = idiom_process_lookup(t)->pid;
    assert(idiom_process_cancel_scoped(t) == 137); assert_reaped(pid);
    pass("explicit asynchronous cancellation and reaping");
    idiom_issue_push();
    if (setjmp(*idiom_issue_env()) == 0) {
        (void)idiom_process_wait_scoped(t); abort();
    } else { assert(!strcmp(idiom_issue_take("ProcessFailure"), "invalid or completed process ticket")); }
    pass("completed process ticket rejected");
    t = idiom_process_start_scoped(args_sleep()); pid = idiom_process_lookup(t)->pid;
    uint64_t worker = idiom_task_spawn(foreign_process_cb, (int64_t)t);
    struct idiom_task_result result = idiom_task_join(worker);
    assert(result.status == IDIOM_TASK_ISSUE && !strcmp(result.issue, "ProcessFailure"));
    assert(idiom_process_cancel_scoped(t) == 137); assert_reaped(pid);
    pass("foreign-context process ticket rejected without affecting owner");
    const char *data[] = {"/bin/sh", "-c", "exit 23"};
    idiom_list_str a = { (const char **)data, 3, 3 };
    t = idiom_process_start_scoped(a); pid = idiom_process_lookup(t)->pid;
    assert(idiom_process_wait_scoped(t) == 23); assert_reaped(pid);
    pass("asynchronous wait preserves child exit status");
}
static void *destructor_worker(void *opaque) {
    pid_t *out = opaque;
    assert(idiom_r_compute(10) == 310);
    uint64_t t = idiom_process_start_scoped(args_sleep());
    *out = idiom_process_lookup(t)->pid;
    /* Deliberately omit idiom_cleanup. POSIX TLS destructor owns cleanup. */
    return NULL;
}
struct channel_worker { struct idiom_int_channel *c; int64_t base; };
static void *producer(void *opaque) {
    struct channel_worker *w = opaque;
    for (int64_t i=0; i<2000; ++i) {
        enum idiom_channel_status q;
        do { q=idiom_int_channel_send(w->c,w->base+i); if (q==IDIOM_CHANNEL_FULL) sched_yield(); } while(q==IDIOM_CHANNEL_FULL);
        assert(q==IDIOM_CHANNEL_OK);
    }
    return NULL;
}
static void check_channel(void) {
    struct idiom_int_channel c;
    assert(!idiom_int_channel_init(&c,0)); assert(idiom_int_channel_init(&c,7));
    int64_t value; assert(idiom_int_channel_receive(&c,&value)==IDIOM_CHANNEL_EMPTY);
    for (int i=0;i<7;++i) assert(idiom_int_channel_send(&c,i)==IDIOM_CHANNEL_OK);
    assert(idiom_int_channel_send(&c,7)==IDIOM_CHANNEL_FULL);
    for (int i=0;i<7;++i) { assert(idiom_int_channel_receive(&c,&value)==IDIOM_CHANNEL_OK); assert(value==i); }
    pass("bounded FIFO channel full and empty controls");
    pthread_t threads[4]; struct channel_worker workers[4]; bool seen[8000]={false};
    for (int i=0;i<4;++i) { workers[i]=(struct channel_worker){&c,i*2000}; assert(!pthread_create(&threads[i],NULL,producer,&workers[i])); }
    for (int i=0;i<8000;++i) {
        enum idiom_channel_status q;
        do { q=idiom_int_channel_receive(&c,&value); if(q==IDIOM_CHANNEL_EMPTY) sched_yield(); } while(q==IDIOM_CHANNEL_EMPTY);
        assert(q==IDIOM_CHANNEL_OK && value>=0 && value<8000 && !seen[value]); seen[value]=true;
    }
    for(int i=0;i<4;++i) assert(!pthread_join(threads[i],NULL));
    for(int i=0;i<8000;++i) assert(seen[i]);
    pass("four concurrent producers transfer 8000 unique integers");
    assert(idiom_int_channel_send(&c,17)==IDIOM_CHANNEL_OK); idiom_int_channel_close(&c);
    assert(idiom_int_channel_send(&c,18)==IDIOM_CHANNEL_CLOSED);
    assert(idiom_int_channel_receive(&c,&value)==IDIOM_CHANNEL_OK && value==17);
    assert(idiom_int_channel_receive(&c,&value)==IDIOM_CHANNEL_CLOSED);
    idiom_int_channel_destroy(&c); pass("closed channel drains and rejects writes");
}
int main(int argc,char **argv) {
    (void)argc;
    char *args[]={argv[0],"parent",NULL}; idiom_set_arguments(2,args);
    const char *parent = idiom_alloc(16); memcpy((char*)parent,"parent-root",12);
    idiom_gc_root((void*)&parent,idiom_gc_trace_string);
    uint64_t tasks[8];
    for(int i=0;i<8;++i) tasks[i]=idiom_task_spawn(compute_cb,i);
    for(int i=0;i<8;++i) { struct idiom_task_result r=idiom_task_join(tasks[i]); assert(r.status==IDIOM_TASK_OK && r.value==300+i); }
    idiom_gc_collect(); assert(!strcmp(parent,"parent-root"));
    assert(idiom_argument_count()==1 && !strcmp(idiom_argument(0),"parent"));
    pass("eight generated IDIOM workers, 2400 list exceptions, parent roots and arguments isolated");
    struct idiom_task_result r=idiom_task_join(idiom_task_spawn(fail_cb,-42));
    assert(r.status==IDIOM_TASK_ISSUE && !strcmp(r.issue,"ScalarFault") && !strcmp(r.message,"-42"));
    pass("scalar exception copied from task to parent result");
    r=idiom_task_join(idiom_task_spawn(aggregate_cb,1));
    assert(r.status==IDIOM_TASK_UNSUPPORTED_ISSUE && !strcmp(r.issue,"Words"));
    pass("unsupported aggregate cross-task transport fails closed");
    uint64_t t=idiom_task_spawn(cancel_cb,9); idiom_task_cancel(t); r=idiom_task_join(t);
    assert(r.status==IDIOM_TASK_CANCELLED && r.value==9); pass("cooperative task cancellation and joining");
    idiom_issue_push();
    if(setjmp(*idiom_issue_env())==0) { (void)idiom_task_spawn(cancel_cb,0); idiom_issue_raise("Unwind","task"); abort(); }
    else { assert(!strcmp(idiom_issue_take("Unwind"),"task")); }
    pass("exception scope cancels and joins child task");
    pid_t pid=0; pthread_t th; assert(!pthread_create(&th,NULL,destructor_worker,&pid)); assert(!pthread_join(th,NULL)); assert(pid>0); assert_reaped(pid);
    pass("TLS destructor reaps abandoned child and frees worker heap");
    check_resources(); check_channel();
    idiom_cleanup(); assert(idiom_context_current()->heap==NULL && idiom_issue_top==NULL && idiom_context_current()->resources==NULL);
    idiom_cleanup(); pass("context can be recreated after deterministic cleanup");
    return 0;
}
