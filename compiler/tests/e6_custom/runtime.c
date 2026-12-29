#include "idiom_stage0_runtime.h"
static size_t acquired, disposed;
static int64_t observed[3];
static int64_t build_payload(int64_t input) { ++acquired; return input+1; }
static void drop_payload(int64_t payload) { if (disposed>=3) abort(); observed[disposed++]=payload; }
static void other_drop(int64_t payload) { (void)payload; abort(); }
static void bad_drop(int64_t payload) { (void)payload; idiom_issue_raise("FileResourceFailure", "callback failure"); }
static int64_t bad_build(int64_t input) { idiom_issue_raise("FileResourceFailure", "callback failure"); return input; }
static void single_plan(idiom_custom_acquirer acq, idiom_custom_disposer dispose) {
    idiom_issue_push();
    idiom_issue_resource_plan((const uint64_t[]){idiom_custom_plan_key(1)},1);
    idiom_issue_custom_plan(1,acq,dispose);
    idiom_issue_resource_exit_plan((const unsigned char[]){2},(const int64_t[]){9},(const unsigned char[]){0},1);
}
int main(int argc, char **argv) {
    if(argc==1) {
        for (size_t i=0;i<200;++i) {
            acquired=disposed=0;
            idiom_issue_push();
            idiom_issue_resource_plan((const uint64_t[]){idiom_custom_plan_key(2),idiom_custom_plan_key(1)},2);
            idiom_issue_custom_plan(1,build_payload,drop_payload);
            idiom_issue_custom_plan(2,build_payload,drop_payload);
            idiom_issue_resource_exit_plan((const unsigned char[]){2,4},(const int64_t[]){9},(const unsigned char[]){0},1);
            idiom_custom_token a=idiom_custom_acquire_planned(10,1);
            idiom_custom_token b=idiom_custom_acquire_planned(20,2);
            a=idiom_custom_move_scoped(a);
            if(idiom_custom_payload_scoped(a)!=11||idiom_custom_payload_scoped(b)!=21) return 1;
            idiom_custom_close_result_scoped(a);
            idiom_issue_pop();
            if(acquired!=2||disposed!=2||observed[0]!=11||observed[1]!=21) return 2;
        }
        idiom_cleanup(); return 0;
    }
    if(!strcmp(argv[1],"missing")) {
        idiom_issue_push();idiom_issue_resource_plan((const uint64_t[]){idiom_custom_plan_key(1)},1);
        idiom_issue_resource_exit_plan((const unsigned char[]){2},(const int64_t[]){9},(const unsigned char[]){0},1);
    } else if(!strcmp(argv[1],"duplicate")) {
        idiom_issue_push();idiom_issue_resource_plan((const uint64_t[]){idiom_custom_plan_key(1)},1);
        idiom_issue_custom_plan(1,build_payload,drop_payload);idiom_issue_custom_plan(1,build_payload,drop_payload);
    } else if(!strcmp(argv[1],"class")) {
        idiom_issue_push();idiom_issue_resource_plan((const uint64_t[]){(UINT64_C(3)<<62)|1},1);
    } else if(!strcmp(argv[1],"corrupt")) {
        single_plan(build_payload,drop_payload);(void)idiom_custom_acquire_planned(10,1);
        ((struct idiom_custom_resource *)idiom_context_current()->resources->value)->dispose=other_drop;
        idiom_issue_pop();
    } else if(!strcmp(argv[1],"bad-drop")) {
        single_plan(build_payload,bad_drop);(void)idiom_custom_acquire_planned(10,1);idiom_issue_pop();
    } else if(!strcmp(argv[1],"bad-build")) {
        single_plan(bad_build,drop_payload);(void)idiom_custom_acquire_planned(10,1);
    } else if(!strcmp(argv[1],"wrong-site")) {
        single_plan(build_payload,drop_payload);(void)idiom_custom_acquire_planned(10,2);
    } else return 4;
    return 3; /* invalid plans must never reach this point */
}
