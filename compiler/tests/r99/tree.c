#include <stdbool.h>
#include <assert.h>
#include "../../extensions/tree99.h"
static int live;
static void *box(int x){int *p=malloc(sizeof *p);assert(p);*p=x;live++;return p;}
static void drop(void *p){live--;free(p);}
static void release(void *p){assert(*(int*)p>=2);drop(p);}
int main(void){
    for(int mode=0;mode<4;mode++){
        struct tree89 *tree=calloc(1,sizeof *tree);
        struct node89 *root=push89(tree,NULL,box(1),drop);
        struct transaction99 a={0},b={0};
        assert(begin99(&a,tree,NULL));
        assert(edit99(&a,root,true,box(2),release));
        assert(begin99(&b,tree,&a)&&!finish99(&a,true));
        assert(edit99(&b,root,true,box(3),drop));
        struct node89 *node=root;
        for(int i=0;i<4096;i++){
            node=edit99(&b,node,false,box(i+4),i%2?drop:release);
            assert(node);
        }
        assert(finish99(&b,mode&1));
        assert(*(int*)root->payload==2+(mode&1));
        assert(finish99(&a,mode&2)&&!finish99(&a,false));
        assert(*(int*)root->payload==((mode&2)?2+(mode&1):1));
        assert(live==(mode==3?4097:1));
        destroy89(tree);assert(!live);
    }
}
