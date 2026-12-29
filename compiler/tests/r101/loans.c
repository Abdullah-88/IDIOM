#include "idiom_resource_abi_impl.h"
#include "choice.h"
#include <assert.h>
int main(void){
    idiom_rabi_frame frame;
    idiom_rabi_type ids[]={51,51,52,52};
    idiom_rabi_arg args[4]={0};
    assert(!idiom_rabi_open(ids,4,&frame));
    for(int i=0;i<4;i++){
        args[i].type=ids[i];
        assert(!idiom_rabi_adopt(frame,i,ids[i],malloc(1),free,&args[i].owner));
    }
    for(int i=0;i<2;i++){
        struct choice99 result[2]={0};
        assert(idiom_borrow_Storage_choose(i,args,3,result,2));
        assert(!idiom_borrow_Storage_choose(i,args,4,result,2));
        assert(result[0].origin==(size_t)(1-i)&&result[1].origin==(size_t)(2+i));
        for(int k=0;k<2;k++){
            size_t j=result[k].origin;
            assert(idiom_rabi_release(args[j].owner,ids[j]));
            assert(!idiom_rabi_end_loan(result[k].loan,result[k].type));
        }
    }
    assert(!idiom_rabi_finish(frame));
}
