/* Instrument only the generated translation unit and its runtime header. */
#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
static int liveFiles,blocks,step,failAt;
static FILE *open96(const char *path,const char *mode){
    if(++step==failAt)return NULL;
    FILE *stream=fopen(path,mode);
    assert(stream);
    liveFiles++;
    return stream;
}
static int close96(FILE *file){
    assert(liveFiles>0);
    liveFiles--;
    int rc=fclose(file);
    assert(!rc);
    return rc;
}
static void *alloc96(size_t count,size_t width){
    if(++step==failAt)return NULL;
    void *block=calloc(count,width);
    assert(block);blocks++;
    return block;
}
static void *resize96(void *old,size_t bytes){
    if(++step==failAt)return NULL;
    if(!old)blocks++;
    void *block=realloc(old,bytes);
    assert(block);
    return block;
}
static void release96(void *p){
    if(p){assert(blocks>0);blocks--;}
    free(p);
}
#define main program96
#define fopen open96
#define fclose close96
#define calloc alloc96
#define realloc resize96
#define free release96
#include "generated.c"
#undef main
int main(void){
    char *args[35]={"tree"};
    for(int j=1;j<34;j++)args[j]="/dev/zero";
    int total=0;
    do{
        step=0;
        assert(!program96(34,args));
        assert(!blocks&&!liveFiles);
        if(!failAt){total=step;assert(total>136);}
        else assert(step==failAt);
    }while(++failAt<=total);
    fprintf(stderr,"PASS all %d failed allocation, resize and file-open positions with zero residual owners\n",total);
}
