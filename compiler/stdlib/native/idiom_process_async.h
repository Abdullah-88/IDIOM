#ifndef IDIOM_PROCESS_ASYNC_H
#define IDIOM_PROCESS_ASYNC_H
/* Optional single-unit POSIX runtime extension. Use a scoped process ticket
 * only in its creating runtime context. The resource stack owns cleanup. */
#include "idiom_stage0_runtime.h"
static inline int idiom_process_poll_scoped(uint64_t ticket,int64_t *result){
    if(!result)return EINVAL;
    struct idiom_process_resource *proc=idiom_process_lookup(ticket);
    int status=0;
    pid_t child=idiom_wait_retry(proc->pid,&status,WNOHANG);
    if(!child)return EINPROGRESS;
    if(child<0){
        int err=errno;
        if(err==ECHILD)proc->pid=0;
        return err;
    }
    if(!WIFSIGNALED(status)&&!WIFEXITED(status))return EINPROGRESS;
    proc->pid=0;
    *result=WIFEXITED(status)?WEXITSTATUS(status):128+WTERMSIG(status);
    return 0;
}
/* One sweep, in caller order, with no blocking wait. Zero entries are
 * inactive. The first terminal entry is cleared exactly once. */
static inline int idiom_process_poll_any(uint64_t *tickets,size_t n,size_t *slot,int64_t *result){
    if(!tickets||!n||!slot||!result||n>4096)return EINVAL;
    bool pending=false;
    for(size_t i=0;i<n;i++){
        if(!tickets[i])continue;
        pending=true;
        int status=idiom_process_poll_scoped(tickets[i],result);
        if(status==EINPROGRESS)continue;
        if(!status){tickets[i]=0;*slot=i;}
        return status;
    }
    return pending?EINPROGRESS:ECHILD;
}
#endif
