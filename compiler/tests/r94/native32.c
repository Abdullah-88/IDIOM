/* Linux x86 freestanding exercise of the tree runtime with real descriptors
   and a bounded test arena. No 32-bit libc needed. */
#include "idiom_tree92.h"
static unsigned char arena[131072] __attribute__((aligned(16)));
static int used,blocks,files,attempt,fail;
static void finish(int status){
#ifdef __x86_64__
    __asm__ volatile("syscall"::"a"(60L),"D"((long)status):"memory","rcx","r11");
#else
    __asm__ volatile("int $0x80"::"a"(1),"b"(status):"memory");
#endif
    __builtin_unreachable();
}
void *memset(void *p,int v,size_t n){
    volatile unsigned char *q=p;
    while(n--)*q++=v;
    return p;
}
void *calloc(size_t count,size_t width){
    if(++attempt==fail)return NULL;
    unsigned n=count*width;
    if(n+used+32>sizeof arena)finish(1);
    unsigned *p=(unsigned *)(arena+used);
    used+=(n+31)&~15;
    *p=n;blocks++;
    return memset(p+4,0,n);
}
void free(void *p){
    if(!p)return;
    unsigned *size=(unsigned *)p-4;
    if(!*size)finish(2);
    *size=0;blocks--;
}
void *realloc(void *p,size_t width){
    unsigned char *q=calloc(1,width);
    if(p&&q){
        unsigned n=((unsigned *)p)[-4];
        for(unsigned i=0;i<n&&i<width;i++)q[i]=((unsigned char *)p)[i];
        free(p);
    }
    return q;
}
FILE *fopen(const char *path,const char *mode){
    int fd;
    if(++attempt==fail)return NULL;
#ifdef __x86_64__
    __asm__ volatile("syscall":"=a"(fd):"a"(2L),"D"(path),"S"(0L),"d"(0L):"memory","rcx","r11");
#else
    __asm__ volatile("int $0x80":"=a"(fd):"a"(5),"b"(path),"c"(0),"d"(0):"memory");
#endif
    if(fd<0)finish(3);
    files++;return (FILE *)(uintptr_t)(fd+1);
}
int fclose(FILE *file){
    int ret;
#ifdef __x86_64__
    __asm__ volatile("syscall":"=a"(ret):"a"(3L),"D"((uintptr_t)file-1):"memory","rcx","r11");
#else
    __asm__ volatile("int $0x80":"=a"(ret):"a"(6),"b"((uintptr_t)file-1):"memory");
#endif
    if(ret)finish(4);
    files--;return 0;
}
static int trial(void){
    Frame92 f={0};
    int result=0;
    for(int i=0;i<65;i++){
        if(!open92(&f,1,"/dev/null"))goto done;
        build92(&f,3,1,2);
        if(!push92(&f,0,3))goto done;
    }
    if(!open92(&f,1,"/dev/null"))goto done;
    build92(&f,2,1,0);
    result=f.nodes[2]->children.len==65;
done:
    finish92(&f);return result;
}
__attribute__((force_align_arg_pointer)) void _start(void){
    for(fail=0;fail<=138;fail++){
        used=attempt=0;
        if(trial()!=(fail==0)||files||blocks||attempt!=(fail?fail:138))finish(5);
    }
    finish(0);
}
