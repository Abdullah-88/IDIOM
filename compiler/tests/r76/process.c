#include "idiom_process_async.h"
#include <assert.h>
static uint64_t start(const char **args,size_t n){
    return idiom_process_start_scoped((idiom_list_str){args,n,n});
}
static void round_trip(void){
    const char *slow[]={"/bin/sleep","20"};
    const char *fast[]={"/bin/false"};
    const char *invalid[]={"/dev/null/nonexistent"};
    uint64_t ids[2]={0};
    struct idiom_runtime_context *ctx=idiom_context_current();
    struct idiom_resource *mark=ctx->resources;
    ids[0]=start(slow,2);
    ids[1]=start(fast,1);
    size_t slot=5;
    int64_t result=-4;
    assert(idiom_process_poll_scoped(ids[0],&result)==EINPROGRESS&&result==-4);
    int rc=EINPROGRESS;
    for(int n=0;n<5000&&rc==EINPROGRESS;n++){
        rc=idiom_process_poll_any(ids,2,&slot,&result);
        if(rc==EINPROGRESS)nanosleep(&(struct timespec){.tv_nsec=1000000},NULL);
    }
    assert(!rc&&slot==1&&result==1&&ids[1]==0&&ids[0]!=0);
    assert(idiom_process_cancel_scoped(ids[0])==128+SIGKILL);
    ids[0]=0;
    assert(idiom_process_poll_any(ids,2,&slot,&result)==ECHILD);
    idiom_resources_restore(ctx,mark);
    idiom_issue_push();
    if(!setjmp(*idiom_issue_env())){
        start(slow,2);
        start(invalid,1);
        abort();
    }
    assert(!strcmp(idiom_issue_take("ProcessFailure"),"cannot start process"));
    assert(ctx->resources==mark);
    int status;
    assert(waitpid(-1,&status,WNOHANG)==-1&&errno==ECHILD);
}
int main(void){
    for(int n=0;n<32;n++)round_trip();
    idiom_cleanup();
    puts("PASS 32 process groups, nonblocking poll, selective child cancellation and exceptional reaping");
}
