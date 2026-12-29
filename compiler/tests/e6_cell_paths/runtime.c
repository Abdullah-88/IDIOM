#define _POSIX_C_SOURCE 200809L
#include "idiom_stage0_runtime.h"
#include <assert.h>
static unsigned drops;
static int64_t acquire(int64_t x) { return x; }
static void dispose(int64_t x) { (void)x; ++drops; }
static void plan(void) {
    idiom_issue_push();
    idiom_issue_resource_plan((const uint64_t[]){idiom_custom_plan_key(11)},1);
    idiom_issue_custom_plan(11,acquire,dispose);
    idiom_issue_custom_owner_plan(101,11);
    idiom_issue_custom_replacement_plan(101,21);
    idiom_issue_custom_replacement_plan(101,22);
    idiom_issue_resource_exit_plan((const unsigned char[]){2,2,4,2,2,1},(const int64_t[]){0,0,50,51,52,11},(const unsigned char[]){0,0,1,1,1,1},6);
    idiom_issue_resource_exact_exception((const char *const[]){"","","Fault","Fault","Fault","FileResourceFailure"},6);
    idiom_issue_resource_exact_owner_sites((const uint64_t[]){21,22,21,21,22,0},6);
}
static struct idiom_custom_resource *find(idiom_custom_owner h) {
    struct idiom_issue_frame *f; size_t i; return idiom_custom_owner_find(h,101,&f,&i);
}
static void scenario(unsigned mode, bool corrupt) {
    drops=0; plan();
    if (setjmp(*idiom_issue_env())==0) {
        idiom_custom_owner h=idiom_custom_owner_open_planned(1,101,11);
        uint64_t site=mode==2?22:21;
        idiom_custom_owner_replace_planned(h,101,site,2);
        if (mode==0) { if(corrupt) find(h)->owner_acquisition=11; idiom_issue_pop(); }
        else {
            if(mode==3) idiom_custom_owner_close(h,101);
            if(corrupt) find(h)->owner_acquisition=site==21?22:21;
            idiom_issue_note_origin(NULL,mode==3?50:mode==2?52:51);
            idiom_issue_raise("Fault","path"); abort();
        }
    } else { (void)idiom_issue_take("Fault"); }
    assert(drops==2);
}
int main(int argc,char **argv) {
    if(argc>1) { scenario((unsigned)atoi(argv[1]),true); abort(); }
    for(unsigned n=0;n<100;n++) for(unsigned m=0;m<4;m++) scenario(m,false);
    idiom_cleanup(); puts("400 exact owner-site paths passed"); return 0;
}
