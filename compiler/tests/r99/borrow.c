#include "idiom_resource_abi_impl.h"
#include "borrow99.h"
#include <assert.h>
static void read99(void *value,void *out){*(int*)out=*(int*)value;}
int main(void){
    idiom_rabi_type types[]={43,44,45};
    idiom_rabi_frame frame;
    assert(!idiom_rabi_open(types,3,&frame));
    idiom_rabi_arg args[3]={0};
    for(int i=0;i<3;i++){
        int *value=malloc(sizeof *value);*value=80+i;
        args[i].type=types[i];
        assert(!idiom_rabi_adopt(frame,i,types[i],value,free,&args[i].owner));
    }
    for(int i=0;i<3;i++){
        struct choice99 c={0};
        int observed=0;
        assert(!choose99(args,3,i,&c)&&c.type==types[i]&&c.origin==(size_t)i);
        assert(idiom_rabi_release(args[i].owner,c.type));
        assert(!idiom_rabi_visit_exclusive(c.loan,c.type,read99,&observed)&&observed==80+i);
        assert(!idiom_rabi_end_loan(c.loan,c.type));
        assert(idiom_rabi_visit_exclusive(c.loan,c.type,read99,&observed));
    }
    struct choice99 c={0};
    assert(choose99(args,3,3,&c)&&!c.type);
    assert(!idiom_rabi_release(args[2].owner,types[2]));
    assert(choose99(args,3,0,&c)&&!c.type);
    assert(!idiom_rabi_finish(frame));
}
