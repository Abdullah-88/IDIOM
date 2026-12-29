#include "idiom_tree92.h"
__attribute__((export_name("trial")))
int trial(unsigned count){
    Frame92 f={0};
    int result=0;
    for(unsigned i=0;i<count;i++){
        if(!open92(&f,1,"path"))goto done;
        build92(&f,3,1,2);
        if(!push92(&f,0,3))goto done;
    }
    if(!open92(&f,1,"root"))goto done;
    build92(&f,2,1,0);
    Node92 *root=f.nodes[2];
    result=root->children.len==count;
    for(unsigned i=0;i<count;i++)
        if((uintptr_t)root->children.items[i]->payload!=i+1)result=-1;
done:
    finish92(&f);
    return result;
}
