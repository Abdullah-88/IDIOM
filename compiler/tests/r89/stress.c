#include <assert.h>
#include "idiom_blocking_int_channel.h"
static struct e6c_channel queue;
enum { workers=4, per_worker=4096 };
static void *producer89(void *arg){
    int base=*(int*)arg*per_worker;
    for(int i=0;i<per_worker;i++){
        int *item=malloc(sizeof *item);
        assert(item);
        *item=base+i;
        assert(e6c_send(&queue,(intptr_t)item)==E6C_OK);
    }
    return NULL;
}
int main(void){
    pthread_t threads[workers];
    int id[workers],expected[workers]={0};
    assert(e6c_channel_init(&queue,257));
    queue.strings=true;
    for(int i=0;i<workers;i++){
        id[i]=i;
        assert(!pthread_create(&threads[i],NULL,producer89,&id[i]));
    }
    for(int i=0;i<workers*per_worker;i++){
        int64_t raw;
        assert(e6c_receive(&queue,&raw)==E6C_OK);
        int *item=(int *)(intptr_t)raw;
        int who=*item/per_worker;
        assert(who>=0&&who<workers&&*item%per_worker==expected[who]++);
        free(item);
    }
    for(int i=0;i<workers;i++){
        assert(!pthread_join(threads[i],NULL));
        assert(expected[i]==per_worker);
    }
    e6c_close(&queue);
    e6c_channel_destroy(&queue);
    puts("PASS 16384 concurrent transfers with per-producer FIFO and four writers");
}
