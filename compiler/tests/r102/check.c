#include "events96.h"
#include <assert.h>
#include <stdio.h>
enum { N=4000 };
static struct queue96 q[2], *inputs[]={q,q+1};
static int seen[2][N],drops;
static pthread_mutex_t guard=PTHREAD_MUTEX_INITIALIZER;
struct packet { size_t id; int *values; };
static void dispose(void *ptr){
    struct packet *p=ptr;
    free(p->values);free(p);
    pthread_mutex_lock(&guard);drops++;pthread_mutex_unlock(&guard);
}
static void *writer(void *ptr){
    struct queue96 *queue=ptr;
    for(size_t j=0;j<N;j++){
        struct packet *p=malloc(sizeof *p);
        p->id=j;p->values=calloc(j%17+1,sizeof(int));p->values[j%17]=j;
        struct message90 m={queue->family,p,dispose};
        enum delivery90 r;
        while((r=send96(queue,&m))==BUSY90){assert(m.payload==p);sched_yield();}
        assert(r==DELIVERED90&&!m.payload);
    }
    assert(close96(queue));return NULL;
}
static void *reader(void *unused){
    (void)unused;
    size_t cursor=0,index;
    struct message90 m={0};
    for(;;){
        enum delivery90 r=select_take102(inputs,2,-1,5000,&cursor,&index,&m);
        if(r==CLOSED90)return NULL;
        assert(r==DELIVERED90&&index<2&&m.family==index+1);
        struct packet *p=m.payload;
        assert(p->id<N&&p->values[p->id%17]==(int)p->id);
        pthread_mutex_lock(&guard);assert(!seen[index][p->id]++);pthread_mutex_unlock(&guard);
        drop90(&m);
    }
}
int main(void){
    assert(open96(q,1)&&open96(q+1,2));q->limit=1;
    size_t cursor=1,index=42;
    struct message90 m={0};
    assert(select_take102(inputs,2,-1,2,&cursor,&index,&m)==BUSY90);
    int cancel=eventfd(1,EFD_NONBLOCK);
    for(int i=0;i<2;i++)assert(select_take102(inputs,2,cancel,0,&cursor,&index,&m)==CANCELLED90);
    assert(index==42&&cursor==1&&!m.payload);close(cancel);
    pthread_t workers[6];
    for(int i=0;i<6;i++)assert(!pthread_create(workers+i,NULL,i<4?reader:writer,i<4?NULL:q+(i-4)));
    for(int i=0;i<6;i++)assert(!pthread_join(workers[i],NULL));
    assert(drops==2*N);
    for(int i=0;i<2;i++){
        for(int j=0;j<N;j++)assert(seen[i][j]==1);
        destroy96(q+i);
    }
    puts("PASS 8000 nested payloads, 2 writers, 4 competing readers, timeout, cancellation, EOF");
}
