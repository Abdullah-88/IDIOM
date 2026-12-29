/* Runtime-level test of saved cleanup marks, not new source-level task syntax. */
#include "idiom_stage0_runtime.h"
#include <assert.h>
static int64_t add(int64_t n) { return n+1; }
static int64_t fail(int64_t n) { (void)n; idiom_issue_raise("WorkerError","checked failure"); return 0; }
static int64_t spin(int64_t n) { while(!idiom_lang_task_cancelled()) {} return n; }
static void rejected(int64_t ticket) {
    idiom_issue_push();
    if(setjmp(*idiom_issue_env())==0) { (void)idiom_lang_task_join(ticket); abort(); }
    else { assert(idiom_issue_matches("TaskFailure")); assert(strstr(idiom_issue_take("TaskFailure"),"invalid, foreign or joined")); }
}
static void failure(void) {
    idiom_issue_push();
    if(setjmp(*idiom_issue_env())==0) {
        int64_t t=idiom_lang_task_start(fail,0); (void)idiom_lang_task_join(t); abort();
    } else { assert(idiom_issue_matches("TaskFailure")); assert(!strcmp(idiom_issue_take("TaskFailure"),"WorkerError: checked failure")); }
}
static void cancelled(void) {
    idiom_issue_push();
    if(setjmp(*idiom_issue_env())==0) {
        int64_t t=idiom_lang_task_start(spin,0); assert(!idiom_lang_task_cancel(t)); (void)idiom_lang_task_join(t); abort();
    } else { assert(idiom_issue_matches("TaskFailure")); assert(!strcmp(idiom_issue_take("TaskFailure"),"task cancelled")); }
}
int main(void) {
    idiom_issue_push();
    if(setjmp(*idiom_issue_env())!=0) abort();
    int64_t t=idiom_lang_task_start(add,41);
    /* This node is the inner exception frame's saved mark. */
    struct idiom_resource *mark=idiom_resource_scope_mark();
    idiom_issue_push();
    if(setjmp(*idiom_issue_env())==0) {
        assert(idiom_lang_task_join(t)==42);
        assert(idiom_resource_scope_mark()==mark);
        idiom_issue_raise("Check","unwind across joined mark");
    } else { assert(idiom_issue_matches("Check")); assert(!strcmp(idiom_issue_take("Check"),"unwind across joined mark")); }
    assert(idiom_resource_scope_mark()==mark);
    rejected(t);
    /* Repeated joins in one live frame do not exhaust the 256 live-task cap. */
    for(int i=0;i<600;i++) { int64_t next=idiom_lang_task_start(add,i); assert(idiom_lang_task_join(next)==i+1); }
    for(int i=0;i<40;i++) { failure(); cancelled(); }
    idiom_issue_pop();
    assert(idiom_resource_scope_mark()==NULL);
    idiom_cleanup();
    puts("PASS 600 joins, nested saved mark, stale ticket, 40 failure and cancellation pairs");
    return 0;
}
