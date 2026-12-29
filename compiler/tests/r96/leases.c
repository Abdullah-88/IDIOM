#include "leases96.h"
#include <assert.h>
#include <stdio.h>
#include <sched.h>
static struct bank96 bank;
static int total;
static void *worker(void *arg){
    struct lease96 *other=arg,*mine=NULL;
    assert(release96(&bank,&other)==EPERM);
    struct request96 r[]={{90000,true},{1,false}};
    for(int i=0;i<1000;i++){
        int rc;
        while((rc=claim96(&bank,r,2,&mine))==EBUSY)sched_yield();
        assert(!rc);
        total++;
        assert(!release96(&bank,&mine));
    }
    return NULL;
}
int main(void){
    assert(!init_bank96(&bank)&&!resize_bank96(&bank,90001));
    struct lease96 *a=NULL,*b=NULL;
    const struct request96 read[]={{90000,true}},mixed[]={{1,false},{90000,false}},dup[]={{2,false},{2,true}};
    assert(!claim96(&bank,read,1,&a));
    assert(destroy_bank96(&bank)==EBUSY);
    assert(claim96(&bank,mixed,2,&b)==EBUSY&&!b);
    assert(!claim96(&bank,mixed,1,&b)&&!release96(&bank,&b));
    assert(claim96(&bank,dup,2,&b)==EINVAL);
    pthread_t threads[4];
    for(int i=0;i<4;i++)assert(!pthread_create(threads+i,NULL,worker,a));
    for(int i=0;i<10;i++)assert(!resize_bank96(&bank,90001+i));
    for(int i=0;i<4;i++)assert(!pthread_join(threads[i],NULL));
    assert(total==4000&&!release96(&bank,&a)&&!a);
    assert(!resize_bank96(&bank,1024));
    assert(claim96(&bank,read,1,&a)==ERANGE);
    struct request96 large[1024];
    for(int i=0;i<1024;i++)large[i]=(struct request96){1023-i,false};
    assert(!claim96(&bank,large,1024,&a)&&!release96(&bank,&a));
    assert(!destroy_bank96(&bank));
    puts("PASS 1024-lock atomic claim, resize with readers, foreign release rejection, failed preflight and 4000 exclusive updates");
}
