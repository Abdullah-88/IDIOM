#include "idiom_borrow_batch.h"
#include <assert.h>
extern idiom_rabi_status sum_pair(const idiom_rabi_loan *,size_t,void *);
static int drops;
static void drop(void *p){(void)p;drops++;}
int main(void){
    int values[]={17,25},total=0;
    idiom_rabi_frame frame;
    idiom_rabi_type types[]={101,102};
    idiom_borrow_arg args[2];
    assert(!idiom_rabi_open(types,2,&frame));
    for(size_t i=0;i<2;i++){
        idiom_rabi_owner owner;
        assert(!idiom_rabi_adopt(frame,i,types[i],values+i,drop,&owner));
        args[i].type=types[i];
        assert(!idiom_rabi_borrow_exclusive(owner,types[i],&args[i].parent));
    }
    idiom_borrow_arg bad[]={args[0],args[0]};
    assert(idiom_borrow_call(bad,2,sum_pair,&total)!=0);
    args[1].type=103;
    assert(idiom_borrow_call(args,2,sum_pair,&total)!=0&&total==0);
    args[1].type=102;
    assert(!idiom_borrow_call(args,2,sum_pair,&total)&&total==42);
    for(int i=1;i>=0;i--)assert(!idiom_rabi_end_loan(args[i].parent,types[i]));
    assert(!idiom_rabi_finish(frame)&&drops==2);
}
