#define _GNU_SOURCE
#include "../../extensions/select99.h"
#include <sys/socket.h>
#include <sys/wait.h>
#include <netdb.h>
#include <assert.h>
static void *resolver(void *arg){
    struct addrinfo *results=NULL;
    assert(!getaddrinfo("localhost",NULL,NULL,&results));
    freeaddrinfo(results);
    assert(signal96(*(int*)arg));
    return NULL;
}
int main(void){
    int net[2],child[2],dns=eventfd(0,EFD_CLOEXEC),stop=eventfd(0,EFD_CLOEXEC);
    struct queue96 q;
    assert(open96(&q,7)&&dns>=0&&stop>=0);
    assert(!socketpair(AF_UNIX,SOCK_STREAM,0,net)&&!pipe(child));
    struct source99 s[]={{NETWORK99,net[0],POLLIN},{DNS99,dns,POLLIN},
                         {PROCESS99,child[0],POLLIN},{CHANNEL99,q.ready,POLLIN}};
    size_t cursor=0;
    struct event99 e;
    assert(!select99(s,4,stop,0,&cursor,&e));
    pid_t pid=fork();assert(pid>=0);
    if(!pid)_exit(write(child[1],"x",1)!=1);
    int status;assert(waitpid(pid,&status,0)==pid&&status==0);
    pthread_t thread;
    assert(!pthread_create(&thread,NULL,resolver,&dns));
    assert(!pthread_join(thread,NULL));
    assert(write(net[1],"y",1)==1&&close96(&q));
    for(int n=0;n<12;n++){
        assert(select99(s,4,stop,500,&cursor,&e)==1);
        assert(e.index==(size_t)n%4&&e.kind==s[e.index].kind&&(e.flags&POLLIN));
    }
    assert(signal96(stop));
    assert(select99(s,4,stop,-1,&cursor,&e)==-1&&errno==ECANCELED&&cursor==0);
    close(dns);
    assert(select99(s,4,-1,0,&cursor,&e)==-1&&errno==EBADF);
    close(stop);destroy96(&q);
    for(int i=0;i<2;i++){close(net[i]);close(child[i]);}
}
