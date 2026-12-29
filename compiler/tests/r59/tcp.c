#include "idiom_resource_abi_impl.h"
#include "idiom_tcp_stream.h"
#include <assert.h>
#include <dirent.h>
static int count_fds(void){
    DIR *dir=opendir("/proc/self/fd");assert(dir);
    int n=0;while(readdir(dir))n++;closedir(dir);return n;
}
int main(void){
    int initial=count_fds();
    int listener=socket(AF_INET,SOCK_STREAM|SOCK_CLOEXEC,0);assert(listener>=0);
    struct sockaddr_in addr={.sin_family=AF_INET,.sin_addr.s_addr=htonl(INADDR_LOOPBACK)};
    socklen_t len=sizeof addr;
    assert(!bind(listener,(struct sockaddr *)&addr,len)&&!listen(listener,4));
    assert(!getsockname(listener,(struct sockaddr *)&addr,&len));
    idiom_rabi_type type=IDIOM_TCP_TYPE;idiom_rabi_frame frame;
    idiom_rabi_owner h={0};
    assert(!idiom_rabi_open(&type,1,&frame));
    for(int i=0;i<128;i++){
        int prior=count_fds();
        assert(!idiom_tcp_connect4(frame,0,addr.sin_addr,ntohs(addr.sin_port),1000,&h));
        int peer=accept(listener,NULL,NULL);assert(peer>=0);
        size_t n;char buf[4];
        assert(!idiom_tcp_write_all(h,"test",4,&n)&&n==4);
        assert(recv(peer,buf,4,MSG_WAITALL)==4&&!memcmp(buf,"test",4));
        assert(send(peer,"X",1,0)==1);
        assert(!idiom_tcp_read_some(h,buf,4,&n)&&n==1&&buf[0]=='X');
        close(peer);
        assert(!idiom_tcp_read_some(h,buf,4,&n)&&n==0);
        idiom_rabi_loan l;
        assert(!idiom_rabi_borrow_exclusive(h,type,&l));
        assert(idiom_tcp_write_all(h,"x",1,&n)==EBUSY);
        assert(!idiom_rabi_end_loan(l,type));
        if(i%2)assert(!idiom_rabi_release(h,type));
        else{assert(!idiom_rabi_finish(frame));assert(!idiom_rabi_open(&type,1,&frame));}
        assert(idiom_tcp_read_some(h,buf,4,&n)==EBADF);
        assert(count_fds()==prior);
    }
    close(listener);
    uint64_t old=h.ticket;
    assert(idiom_tcp_connect4(frame,0,addr.sin_addr,ntohs(addr.sin_port),1000,&h)!=0&&old==h.ticket);
    assert(!idiom_rabi_finish(frame));idiom_cleanup();assert(count_fds()==initial);
    puts("TCP loopback, EOF, stale owner, loan, refusal and descriptor balance passed");
}
