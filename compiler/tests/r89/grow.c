#include <stdlib.h>
#include <assert.h>
static int fail;
#define calloc(n,s) (fail ? NULL : calloc(n,s))
#include "idiom_blocking_int_channel.h"
#undef calloc
static void pop(struct e6c_channel *c,int expected){
    int64_t value;
    assert(e6c_receive(c,&value)==E6C_OK);
    int *p=(int *)(intptr_t)value;
    assert(*p==expected);
    free(p);
}
int main(void){
    for(int limit=8;limit<=64;limit*=2){
        struct e6c_channel c;
        fail=0;
        assert(e6c_channel_init(&c,33));
        assert(c.allocated==8);
        c.strings=true;
        for(int i=0;i<38;i++){
            if(i==8)for(int j=0;j<5;j++)pop(&c,j);
            int *p=malloc(sizeof *p);
            *p=i;
            fail=i==limit+5;
            int status=e6c_send(&c,(intptr_t)p);
            if(fail){
                assert(status==E6C_CLOSED && c.failed && c.closed && c.size==(size_t)limit);
                free(p);
                break;
            }
            assert(status==E6C_OK);
        }
        if(!fail)assert(c.allocated==33 && c.size==33);
        e6c_close(&c);
        while(c.size>1)pop(&c,(fail?limit:33)+5-c.size);
        e6c_channel_destroy(&c);
    }
    puts("PASS managed ring wraparound, growth, failure and destruction");
}
