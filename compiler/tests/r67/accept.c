#define _POSIX_C_SOURCE 200809L
#include "idiom_shared_runtime.h"
#include "idiom_network.h"
#include <assert.h>
int main(void){
    idiom_rabi_frame frame;
    idiom_rabi_type type=IDIOM_LISTENER_TYPE;
    idiom_rabi_owner owner;
    assert(!idiom_rabi_open(&type,1,&frame));
    r61_listen(frame,0,0,&owner);
    struct idiom_accept_request first={0},other={0};
    int fd=-1;
    assert(!idiom_accept_begin(&first,owner));
    assert(idiom_accept_poll(&first,&fd)==EINPROGRESS&&fd==-1);
    assert(idiom_accept_begin(&other,owner)==EBUSY);
    assert(idiom_rabi_release(owner,type)!=IDIOM_RABI_OK);
    assert(idiom_accept_cancel(&first)==ECANCELED);
    assert(idiom_accept_poll(&first,&fd)==EINVAL);
    int port=r61_listener(owner,false);
    assert(port>0);
    assert(!idiom_accept_begin(&other,owner));
    int client=socket(AF_INET,SOCK_STREAM,0);
    struct sockaddr_in peer={.sin_family=AF_INET,.sin_port=htons((unsigned short)port),
                             .sin_addr.s_addr=htonl(INADDR_LOOPBACK)};
    assert(client>=0&&!connect(client,(void *)&peer,sizeof peer));
    int status;
    while((status=idiom_accept_poll(&other,&fd))==EINPROGRESS){}
    assert(!status&&fd>=0&&!other.active&&other.fd==-1);
    assert(fcntl(fd,F_GETFD)&FD_CLOEXEC);
    close(fd);close(client);
    assert(!idiom_rabi_release(owner,type));
    assert(!idiom_rabi_finish(frame));
    puts("PASS accept cancellation, exclusive pin, descriptor handoff and cleanup");
}
