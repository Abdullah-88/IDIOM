#ifndef IDIOM_RESOURCE_TREE89_H
#define IDIOM_RESOURCE_TREE89_H
#include "idiom_resource_abi.h"
#include <stdlib.h>
/* Single owner. Each payload passes to the tree on successful insertion.
 * Use only external boxes and nonthrowing disposal callbacks. Nodes stay
 * at stable addresses until the tree's ABI owner is destroyed. */
struct tree89;
struct node89 {
    struct tree89 *tree;
    struct node89 *parent,*first,*next;
    void *payload;
    idiom_rabi_disposer drop;
};
struct tree89 { struct node89 *root; };
static struct node89 *push89(struct tree89 *tree,struct node89 *parent,
                             void *payload,idiom_rabi_disposer drop){
    if(!tree||!payload||!drop||(parent?parent->tree!=tree:tree->root!=NULL))return NULL;
    struct node89 *node=malloc(sizeof *node);
    if(!node)return NULL;
    struct node89 **slot=parent?&parent->first:&tree->root;
    *node=(struct node89){tree,parent,NULL,*slot,payload,drop};
    *slot=node;
    return node;
}
/* Iterative postorder teardown with O(1) additional space. */
static void destroy89(void *box){
    struct tree89 *tree=box;
    struct node89 *node=tree->root;
    while(node){
        if(node->first){
            struct node89 *child=node->first;
            node->first=child->next;
            node=child;
        }else{
            struct node89 *parent=node->parent;
            node->drop(node->payload);
            free(node);
            node=parent;
        }
    }
    free(tree);
}
static idiom_rabi_status adopt89(idiom_rabi_frame frame,size_t slot,idiom_rabi_type family,
                                  struct tree89 **box,idiom_rabi_owner *out){
    idiom_rabi_status status=idiom_rabi_adopt(frame,slot,family,*box,destroy89,out);
    if(!status)*box=NULL;
    return status;
}
#endif
