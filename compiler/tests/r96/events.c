#include "events96.h"
#include <assert.h>
#include <sys/socket.h>
#include <sys/wait.h>
struct packet {int producer,index;char *data;};
static int released;
static void dispose(void *p){
    struct packet *item=p;
    free(item->data);free(item);released++;
}
static struct message90 make(int worker,int index){
    struct packet *p=malloc(sizeof *p);assert(p);
    *p=(struct packet){worker,index,calloc(17,1)};assert(p->data);
    return (struct message90){77,p,dispose};
}
static struct queue96 queue;
static void *write_many(void *arg){
    for(int i=0;i<2048;i++){
        struct message90 m=make((int)(intptr_t)arg,i);
        assert(send96(&queue,&m)==DELIVERED90&&!m.payload);
    }
    return NULL;
}
int main(void){
    int pair[2],pipefd[2],cancel=eventfd(0,EFD_CLOEXEC|EFD_NONBLOCK);
    assert(cancel>=0&&!socketpair(AF_UNIX,SOCK_STREAM,0,pair)&&!pipe(pipefd));
    assert(open96(&queue,77));
    struct pollfd fds[4]={{queue.ready,POLLIN,0},{pair[0],POLLIN,0},{pipefd[0],POLLIN,0}};
    assert(!wait96(fds,3,cancel,1));
    struct message90 m=make(0,0);m.family=76;
    assert(send96(&queue,&m)==INVALID90&&m.payload);
    m.family=77;assert(send96(&queue,&m)==DELIVERED90);
    assert(write(pair[1],"a",1)==1);
    pid_t child=fork();assert(child>=0);
    if(!child)_exit(write(pipefd[1],"b",1)!=1);
    int status;assert(waitpid(child,&status,0)==child&&status==0);
    assert(wait96(fds,3,cancel,2000)==3);
    assert(signal96(cancel)&&wait96(fds,3,cancel,0)==-1&&errno==ECANCELED);
    assert(take96(&queue,&m)==DELIVERED90);
    drop90(&m);close(cancel);close(pair[0]);close(pair[1]);close(pipefd[0]);close(pipefd[1]);
    pthread_t threads[4];int seq[4]={0};
    for(int i=0;i<4;i++)assert(!pthread_create(threads+i,NULL,write_many,(void*)(intptr_t)i));
    for(int i=0;i<8192;i++){
        assert(wait96(fds,1,-1,5000)==1);
        assert(take96(&queue,&m)==DELIVERED90);
        struct packet *p=m.payload;assert(p->index==seq[p->producer]++);
        drop90(&m);
    }
    for(int i=0;i<4;i++)assert(!pthread_join(threads[i],NULL)&&seq[i]==2048);
    assert(!wait96(fds,1,-1,0));
    write_many(NULL);assert(close96(&queue));
    m=make(0,0);assert(send96(&queue,&m)==CLOSED90&&m.payload);
    drop90(&m);destroy96(&queue);
    assert(released==10242);
    assert(open96(&queue,77));
    struct message90 group[33];
    for(int i=0;i<33;i++)group[i]=make(5,i);
    group[32].family=9;
    assert(publish96(&queue,group,33)==INVALID90&&queue.used==0);
    for(int i=0;i<33;i++)assert(group[i].payload);
    group[32].family=77;
    struct message90 duplicate[]={group[0],group[0]};
    assert(publish96(&queue,duplicate,2)==INVALID90);
    assert(publish96(&queue,group,33)==DELIVERED90);
    for(int i=0;i<33;i++){
        assert(!group[i].payload&&take96(&queue,&m)==DELIVERED90);
        assert(((struct packet*)m.payload)->index==i);drop90(&m);
    }
    destroy96(&queue);assert(released==10275);
    assert(open96(&queue,77));fds[0].fd=queue.ready;
    assert(close96(&queue)&&wait96(fds,1,-1,0)==1&&take96(&queue,&m)==CLOSED90);
    destroy96(&queue);
    puts("PASS poll queue/socket/child, cancellation precedence, 8192 FIFO transfers and atomic batch rollback and 10275 payload disposals");
}
