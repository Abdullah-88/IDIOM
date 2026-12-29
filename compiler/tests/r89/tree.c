#include "idiom_resource_abi_impl.h"
#include "resource_tree89.h"
#include <assert.h>
static size_t disposed[3];
static void close89(void *file){assert(!fclose(file));}
static void count89(void *p){++*(size_t *)p;}
static void populate(idiom_rabi_frame frame,size_t slot,int generation,idiom_rabi_owner *out){
    struct tree89 *tree=calloc(1,sizeof *tree);
    struct node89 *root=push89(tree,NULL, &disposed[generation],count89),*last=root;
    assert(root && !push89(tree,NULL,root,count89));
    for(int i=0;i<4096;i++){
        last=push89(tree,last,&disposed[generation],count89);
        assert(last);
    }
    assert(push89(tree,root,&disposed[generation],count89));
    assert(push89(tree,root,fopen("/dev/null","r"),close89));
    assert(adopt89(frame,slot,47,&tree,out)&&tree);
    assert(!adopt89(frame,slot,46,&tree,out)&&!tree);
}
static void trial(int commit){
    idiom_rabi_type types[]={46,46};
    idiom_rabi_frame frames[3];
    idiom_rabi_owner owners[3];
    memset(disposed,0,sizeof disposed);
    assert(!idiom_rabi_open(types,1,&frames[0]));
    populate(frames[0],0,0,&owners[0]);
    for(int i=1;i<=2;i++){
        idiom_rabi_arg arg={owners[i-1],46};
        assert(!idiom_rabi_enter_modes(1,frames[i-1],&arg,1,types,2,0,0,&frames[i]));
        populate(frames[i],1,i,&owners[i]);
    }
    for(int i=2;i>=1;i--){
        idiom_rabi_owner *target=&owners[i-1];
        if(i==1&&!commit)assert(!idiom_rabi_finish(frames[i]));
        else assert(!idiom_rabi_replace_group(&owners[i],&target,types,1));
    }
    assert(disposed[commit?2:0]==0&&disposed[1]==4098);
    assert(!idiom_rabi_finish(frames[0]));
    for(int i=0;i<3;i++)assert(disposed[i]==4098);
}
int main(void){
    trial(0);trial(1);
    puts("PASS recursive external tree nested promotion, abort and exact destruction counts");
}
