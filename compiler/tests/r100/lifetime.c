#include "idiom_resource_abi_impl.h"
#include "lifetime100.h"
#include <assert.h>
int main(void){
    idiom_rabi_type types[]={43,44,UINT64_C(0x1020304050607080)};
    idiom_rabi_frame f;
    assert(!idiom_rabi_open(types,3,&f));
    idiom_rabi_arg args[3]={0};
    for(size_t i=0;i<3;i++){
        args[i].type=types[i];
        assert(!idiom_rabi_adopt(f,i,types[i],malloc(1),free,&args[i].owner));
    }
    unsigned char data[64],map[]={0,1,1,2,2,0};
    size_t len=export100(data,sizeof data,types,3,map,2,3);
    assert(len==38&&data[24]==16&&data[31]==128);
    for(size_t r=0;r<3;r++){
        struct choice99 out[2]={0},busy={0};
        assert(!choose99(args,3,map[2*r+1],&busy));
        assert(acquire100(data,len,r,args,3,out,2)&&!out[0].type&&!out[1].type);
        assert(!idiom_rabi_end_loan(busy.loan,busy.type));
        assert(!acquire100(data,len,r,args,3,out,2));
        for(size_t i=0;i<2;i++){
            assert(out[i].origin==map[2*r+i]&&out[i].type==types[out[i].origin]);
            assert(idiom_rabi_release(args[out[i].origin].owner,out[i].type));
            assert(!idiom_rabi_end_loan(out[i].loan,out[i].type));
        }
    }
    struct choice99 empty[2]={0};
    for(size_t i=0;i<len;i++)assert(acquire100(data,i,0,args,3,empty,2));
    data[10]^=1;assert(acquire100(data,len,0,args,3,empty,2));data[10]^=1;
    data[37]=data[36];assert(acquire100(data,len,0,args,3,empty,2));
    data[37]=3;assert(acquire100(data,len,0,args,3,empty,2));
    assert(!idiom_rabi_finish(f));
}
