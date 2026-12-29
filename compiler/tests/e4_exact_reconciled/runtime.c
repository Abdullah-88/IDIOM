#include "idiom_stage0_runtime.h"
#include <assert.h>
static int dropped;
static int64_t construct(int64_t v) { return v; }
static void dispose(int64_t v) { assert(v==9); ++dropped; }
static void plan(const char *kind) {
    const uint64_t keys[]={idiom_custom_plan_key(1)};
    const unsigned char rows[]={2,2,4,2};
    const int64_t origins[]={7,8,9,10};
    const unsigned char modes[]={1,1,1,0};
    const char *issues[]={"Fault","Fault","Fault",""};
    if (!strcmp(kind,"wrong-issue")) issues[0]="Other";
    idiom_issue_push();
    idiom_issue_resource_plan(keys,1);
    idiom_issue_custom_plan(1,construct,dispose);
    idiom_issue_resource_exit_plan(rows,origins,modes,4);
    if(strcmp(kind,"legacy")) idiom_issue_resource_exact_exception(issues,!strcmp(kind,"wrong-count")?3:4);
}
static void nested(void) {
    void *mark=idiom_issue_mark();
    idiom_issue_push();
    if(setjmp(*idiom_issue_env())==0) {
        idiom_issue_note_origin(mark,999);
        idiom_issue_raise("Fault","nested");
    } else {
        idiom_issue_pop();
        idiom_issue_transfer();
    }
}
static void exercise(const char *kind) {
    void *mark=idiom_issue_mark();
    int before=dropped;
    plan(kind);
    if(setjmp(*idiom_issue_env())==0) {
        idiom_custom_token t=idiom_custom_acquire_planned(9,1);
        if(!strcmp(kind,"consumed")) { idiom_custom_close_result_scoped(t); idiom_issue_note_origin(mark,9); }
        else if(!strcmp(kind,"wrong-vector")) idiom_issue_note_origin(mark,9);
        else if(!strcmp(kind,"wrong-origin")) idiom_issue_note_origin(mark,99);
        else if(!strcmp(kind,"bad-mark")) idiom_issue_note_origin((void *)1,7);
        else if(strcmp(kind,"missing-marker")) idiom_issue_note_origin(mark,!strcmp(kind,"second")?8:7);
        if(!strcmp(kind,"normal")) idiom_issue_pop();
        else if(!strcmp(kind,"nested")) nested();
        else idiom_issue_raise("Fault","message");
    } else {
        const char *msg=idiom_issue_take("Fault");
        assert(!strcmp(msg,!strcmp(kind,"nested")?"nested":"message"));
    }
    assert(dropped==before+1);
}
int main(int argc,char **argv) {
    if(argc>1) { exercise(argv[1]); return 3; }
    for(int i=0;i<100;++i) {
        exercise("first");exercise("second");exercise("consumed");exercise("nested");exercise("normal");exercise("legacy");
    }
    idiom_cleanup();puts("PASS 600 exact/legacy cleanup paths");return 0;
}
