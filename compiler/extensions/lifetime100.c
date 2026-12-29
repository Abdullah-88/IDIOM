#include "lifetime100.h"
#include <string.h>
static int mapping100(const unsigned char *map,size_t n,size_t w,size_t alternatives){
    if(!map||!n||n>255||!w||w>n||!alternatives||alternatives>255)return 0;
    for(size_t row=0;row<alternatives;row++){
        unsigned char seen[256]={0};
        for(size_t j=0;j<w;j++){
            unsigned k=map[row*w+j];
            if(k>=n||seen[k])return 0;
            seen[k]=1;
        }
    }
    return 1;
}
size_t export100(unsigned char *dst,size_t cap,const idiom_rabi_type *types,
                 size_t n,const unsigned char *map,size_t w,size_t rows){
    if(!dst||!types||!mapping100(map,n,w,rows)||cap<8+8*n+w*rows)return 0;
    for(size_t i=0;i<n;i++)if(!types[i])return 0;
    memcpy(dst,"ILT1",4);
    dst[4]=(unsigned char)n;dst[5]=(unsigned char)w;dst[6]=(unsigned char)rows;dst[7]=0;
    for(size_t i=0;i<n;i++)for(int j=0;j<8;j++)
        dst[8+i*8+j]=(unsigned char)(types[i]>>(56-8*j));
    memcpy(dst+8+8*n,map,w*rows);
    return 8+8*n+w*rows;
}
idiom_rabi_status acquire100(const unsigned char *data,size_t size,size_t branch,
                             const idiom_rabi_arg *args,size_t n,
                             struct choice99 *out,size_t w){
    if(!data||!args||!out||size<8||memcmp(data,"ILT1",4)||data[7]||
       n!=data[4]||w!=data[5]||branch>=data[6]||size!=8+n*8+w*data[6])
        return IDIOM_RABI_INVALID;
    const unsigned char *map=data+8+8*n;
    if(!mapping100(map,n,w,data[6]))return IDIOM_RABI_INVALID;
    for(size_t i=0;i<n;i++){
        uint64_t type=0;
        for(int j=0;j<8;j++)type=(type<<8)|data[8+8*i+j];
        if(!type||args[i].type!=type)return IDIOM_RABI_INVALID;
    }
    for(size_t i=0;i<w;i++)if(out[i].type)return IDIOM_RABI_INVALID;
    struct choice99 staged[255]={0};
    for(size_t i=0;i<w;i++){
        idiom_rabi_status rc=choose99(args,n,map[w*branch+i],&staged[i]);
        if(rc){
            while(i){
                --i;
                idiom_rabi_end_loan(staged[i].loan,staged[i].type);
            }
            return rc;
        }
    }
    memcpy(out,staged,sizeof *out*w);
    return IDIOM_RABI_OK;
}
