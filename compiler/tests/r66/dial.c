#define _POSIX_C_SOURCE 200809L
#include "idiom_dial.h"
#include <assert.h>
#include <stdio.h>
#include <time.h>
int main(void){
    int server=socket(AF_INET,SOCK_STREAM,0);
    struct sockaddr_in addr={.sin_family=AF_INET,.sin_addr.s_addr=htonl(INADDR_LOOPBACK)};
    socklen_t size=sizeof addr;
    assert(server>=0&&!bind(server,(void *)&addr,size)&&!listen(server,4));
    assert(!getsockname(server,(void *)&addr,&size));
    char port[8];snprintf(port,sizeof port,"%u",(unsigned)ntohs(addr.sin_port));
    struct idiom_dial d={0};
    for(int i=0;i<3;i++){
        assert(!idiom_dial_begin(&d,"localhost",port));
        assert(idiom_dial_begin(&d,"localhost",port)==EINVAL);
        if(!i){assert(idiom_dial_cancel(&d)==ECANCELED);continue;}
        int fd=-1,status;
        while((status=idiom_dial_poll(&d,&fd))==EINPROGRESS)
            nanosleep(&(struct timespec){.tv_nsec=1000000},NULL);
        assert(!d.active&&!d.addresses&&!d.dns&&d.fd==-1);
        if(i==2){assert(status==ECONNREFUSED&&fd==-1);continue;}
        assert(!status&&fd>=0&&(fcntl(fd,F_GETFL)&O_NONBLOCK));
        int peer=accept(server,NULL,NULL);
        assert(peer>=0&&write(fd,"x",1)==1);
        char b;assert(read(peer,&b,1)==1&&b=='x');
        close(peer);close(fd);close(server);
    }
    puts("PASS async dial cancellation, transfer and refusal");
}
