#include "idiom_stage0_runtime.h"
static int64_t square(int64_t n) { return n*n; }
static int64_t fail(int64_t n) { (void)n; idiom_issue_raise("WorkerFault","failure"); return 0; }
static int64_t spin(int64_t n) { while (!idiom_lang_task_cancelled()) { idiom_alloc(64); idiom_gc_maybe_collect(); } return n; }
int main(void) {
    int64_t a,b;
    idiom_issue_push();
    if (setjmp(*idiom_issue_env()) != 0) return 1;
    a=idiom_lang_task_start(square,7); b=idiom_lang_task_start(square,9);
    if (idiom_lang_task_join(a)!=49 || idiom_lang_task_join(b)!=81) return 2;
    idiom_issue_pop();
    idiom_issue_push();
    if (setjmp(*idiom_issue_env()) == 0) {
        a=idiom_lang_task_start(fail,0); (void)idiom_lang_task_join(a); return 3;
    }
    if (strcmp(idiom_issue_take("TaskFailure"),"WorkerFault: failure")) return 4;
    idiom_issue_push();
    if (setjmp(*idiom_issue_env()) == 0) {
        a=idiom_lang_task_start(spin,0); (void)idiom_lang_task_cancel(a); (void)idiom_lang_task_join(a); return 5;
    }
    if (strcmp(idiom_issue_take("TaskFailure"),"task cancelled")) return 6;
    idiom_issue_push();
    if (setjmp(*idiom_issue_env()) == 0) {
        (void)idiom_lang_task_start(spin,0); idiom_issue_raise("ParentFault","unwind"); return 7;
    }
    if (strcmp(idiom_issue_take("ParentFault"),"unwind")) return 8;
    if (idiom_context_current()->resources) return 9;
    idiom_cleanup(); puts("PASS: results, worker failure, cancellation, unwind and cleanup"); return 0;
}
