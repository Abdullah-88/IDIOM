#include <stdio.h>
#include <stdlib.h>
#include <assert.h>
static unsigned attempt, fail_at, files, blocks;
static void *checked_alloc(size_t count,size_t width){
    if(++attempt==fail_at)return NULL;
    void *p=calloc(count,width);
    if(p)blocks++;
    return p;
}
static void *checked_resize(void *old,size_t width){
    if(++attempt==fail_at)return NULL;
    int fresh=!old;
    void *p=realloc(old,width);
    if(p&&fresh)blocks++;
    return p;
}
static FILE *checked_open(const char *name,const char *mode){
    if(++attempt==fail_at)return NULL;
    FILE *f=fopen(name,mode);
    if(f)files++;
    return f;
}
static void checked_close(FILE *f){assert(files);files--;assert(!fclose(f));}
static void checked_free(void *p){if(p){assert(blocks);blocks--;free(p);}}
#define free checked_free
#define calloc checked_alloc
#define realloc checked_resize
#define fopen checked_open
#define fclose checked_close
#include "idiom_tree92.h"
static int build(void){
    Frame92 f={0};
    int ok=0;
    for(int i=0;i<65;i++){
        if(!open92(&f,1,"/dev/null"))goto done;
        build92(&f,3,1,2);
        if(!push92(&f,0,3))goto done;
    }
    if(!open92(&f,1,"/dev/null"))goto done;
    build92(&f,2,1,0);
    assert(f.nodes[2]->children.len==65);
    ok=1;
done:
    finish92(&f);
    assert(!files&&!blocks);
    return ok;
}
int main(void){
    assert(build());
    unsigned count=attempt;
    for(fail_at=1;fail_at<=count;fail_at++){
        attempt=0;
        assert(!build());
        assert(attempt==fail_at);
    }
    printf("PASS %u injected tree allocation and open failures with zero residual files or blocks\n",count);
}
