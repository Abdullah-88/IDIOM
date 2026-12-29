#include "idiom_shared_runtime.h"
#include "idiom_tcp_async.h"
#include <assert.h>
int main(void){
    int fd[2];
    assert(!socketpair(AF_UNIX,SOCK_STREAM,0,fd));
    idiom_rabi_type type=IDIOM_TCP_TYPE;
    idiom_rabi_frame frame;idiom_rabi_owner owner;
    struct idiom_tcp_payload *p=malloc(sizeof *p);assert(p);p->fd=fd[0];
    assert(!idiom_rabi_open(&type,1,&frame));
    assert(!idiom_rabi_adopt(frame,0,type,p,idiom_tcp_drop,&owner));
    struct idiom_tcp_request r={0},second={0};
    unsigned char bytes[8]={0};
    assert(!idiom_tcp_begin(&r,owner,bytes,8,false));
    assert(idiom_tcp_poll_once(&r)==EINPROGRESS);
    assert(idiom_tcp_begin(&second,owner,bytes,8,true)!=0);
    assert(idiom_rabi_release(owner,type)!=0);
    assert(idiom_tcp_cancel(&r)==ECANCELED);
    assert(!idiom_tcp_begin(&r,owner,bytes,8,false));
    assert(write(fd[1],"ok",2)==2);
    assert(!idiom_tcp_poll_once(&r)&&r.done==2&&!memcmp(bytes,"ok",2));
    assert(!idiom_tcp_begin(&r,owner,bytes,2,true));
    assert(!idiom_tcp_poll_once(&r)&&r.done==2);
    assert(read(fd[1],bytes,2)==2&&!memcmp(bytes,"ok",2));
    close(fd[1]);
    assert(!idiom_tcp_begin(&r,owner,bytes,8,false));
    assert(!idiom_tcp_poll_once(&r)&&r.done==0);
    assert(!idiom_rabi_finish(frame));
}
